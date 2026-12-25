"""Tests for the persistent text-chat application service."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from avalon.backend.commands import CommandContext, CommandRegistry
from avalon.backend.commands.agent import AgentInviteCommand

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import (
    create_database_engine,
    create_session_factory,
)
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent, Chat
from avalon.backend.persistence.workflow_execution_repository import WorkflowExecutionRepository
from avalon.backend.services.chat import (
    ChatBusyError,
    ChatCompressionFailedError,
    ChatMessageDeletionError,
    ChatNotFoundError,
    ChatService,
)
from sqlalchemy import select


DEFAULT_AGENT = SimpleNamespace(
    key="default",
    name="Frieda",
    persona="Du bist Frieda.",
    instructions="Antworte kurz.",
)

HEDWIG_AGENT = SimpleNamespace(
    key="hedwig",
    name="Hedwig",
    persona="Du bist Hedwig.",
    instructions="Hilf beim Forschen.",
)


class FakeRuntime:
    def __init__(self, chunks: list[str] | None = None) -> None:
        self.chunks = chunks or ["Hallo ", "Flo"]
        self.messages: list[dict[str, str]] | None = None
        self.calls: list[list[dict[str, str]]] = []

    async def generate_text_stream(
        self,
        messages: list[dict[str, str]],
        **kwargs,
    ) -> AsyncIterator[str]:
        self.messages = messages
        self.calls.append(messages)
        for chunk in self.chunks:
            yield chunk


def assert_runtime_context(
    messages: list[dict[str, str]],
    expected_context: list[dict[str, str]],
    identity=DEFAULT_AGENT,
) -> None:
    assert messages[0]["role"] == "system"
    assert messages[0]["content"].startswith("Aktuelles Datum und Uhrzeit: ")
    assert "Aktueller Ort: München, Deutschland" in messages[0]["content"]
    assert messages[1:] == [
        {
            "role": "system",
            "content": f"{identity.persona}\n\n{identity.instructions}",
        },
        *expected_context,
    ]


@pytest.fixture
def service(tmp_path: Path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    repository = ChatRepository(create_session_factory(engine))
    runtime = FakeRuntime()

    try:
        yield ChatService(runtime, repository, agents=(DEFAULT_AGENT,)), repository, runtime
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_new_turn_persists_user_and_complete_assistant(service) -> None:
    chat_service, repository, runtime = service

    turn = chat_service.start_turn(None, "Hallo")
    chunks = [chunk async for chunk in chat_service.stream_response(turn)]

    assert chunks == ["Hallo ", "Flo"]
    assert runtime.messages is not None
    assert_runtime_context(
        runtime.messages, [{"role": "user", "content": "Hallo"}]
    )

    messages = repository.get_messages(turn.chat_id)
    assert [(message.role, message.content) for message in messages] == [
        ("user", "Hallo"),
        ("assistant", "Hallo Flo"),
    ]
    assert messages[0].agent_id is None
    assert messages[1].agent_id == 1


@pytest.mark.asyncio
async def test_delete_message_removes_the_selected_suffix(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Frage")
    repository.add_message(chat.id, "assistant", "Erste Antwort")
    selected = repository.add_message(chat.id, "user", "Zweite Frage")
    repository.add_message(chat.id, "assistant", "Zweite Antwort")

    await chat_service.delete_messages_from(chat.id, selected.id)

    assert [(message.role, message.content) for message in repository.get_messages(chat.id)] == [
        ("user", "Erste Frage"),
        ("assistant", "Erste Antwort"),
    ]
    next_message = repository.add_message(chat.id, "user", "Neue Frage")
    assert next_message.seq == 5


@pytest.mark.asyncio
async def test_delete_message_rejects_first_user_message(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Frage")
    selected = repository.get_messages(chat.id)[0]

    with pytest.raises(ChatMessageDeletionError):
        await chat_service.delete_messages_from(chat.id, selected.id)

    assert len(repository.get_messages(chat.id)) == 1


@pytest.mark.asyncio
async def test_delete_message_rejects_active_workflow(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Frage")
    repository.add_message(chat.id, "assistant", "Erste Antwort")
    selected = repository.add_message(chat.id, "user", "Zweite Frage")
    execution = WorkflowExecutionRepository(repository.session_factory).create(
        chat.id, "workflow-1", "test"
    )

    with pytest.raises(ChatBusyError):
        await chat_service.delete_messages_from(chat.id, selected.id)

    assert len(repository.get_messages(chat.id)) == 4
    assert WorkflowExecutionRepository(repository.session_factory).get(execution.id) is not None


class PausedRebuild:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.resume = asyncio.Event()

    async def rebuild_from_original_messages(self, chat, messages):
        del chat, messages
        self.started.set()
        await self.resume.wait()
        return '{"summaries":[],"stars":[]}', 0


def enable_rebuild(chat_id: int, repository: ChatRepository) -> None:
    with repository.session_factory() as session:
        chat = session.get(Chat, chat_id)
        assert chat is not None
        chat.compressed_through_seq = 1
        chat.compression_version = 1
        session.commit()


@pytest.mark.asyncio
async def test_delete_message_preserves_workflow_started_during_rebuild(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Frage")
    repository.add_message(chat.id, "assistant", "Erste Antwort")
    selected = repository.add_message(chat.id, "user", "Zweite Frage")
    enable_rebuild(chat.id, repository)
    paused = PausedRebuild()
    chat_service._compression_service = paused
    original_message_ids = [message.id for message in repository.get_messages(chat.id)]

    deletion = asyncio.create_task(
        chat_service.delete_messages_from(chat.id, selected.id)
    )
    await paused.started.wait()
    execution = WorkflowExecutionRepository(repository.session_factory).create(
        chat.id, "workflow-race", "test"
    )
    paused.resume.set()

    with pytest.raises(ChatBusyError):
        await deletion

    assert [message.id for message in repository.get_messages(chat.id)] == [
        *original_message_ids,
        execution.progress_message_id,
    ]
    assert WorkflowExecutionRepository(repository.session_factory).get(execution.id) is not None


@pytest.mark.asyncio
async def test_delete_message_rejects_history_appended_during_rebuild(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Frage")
    repository.add_message(chat.id, "assistant", "Erste Antwort")
    selected = repository.add_message(chat.id, "user", "Zweite Frage")
    enable_rebuild(chat.id, repository)
    paused = PausedRebuild()
    chat_service._compression_service = paused
    original_message_ids = [message.id for message in repository.get_messages(chat.id)]

    deletion = asyncio.create_task(
        chat_service.delete_messages_from(chat.id, selected.id)
    )
    await paused.started.wait()
    appended = repository.add_message(chat.id, "assistant", "Parallele Nachricht")
    paused.resume.set()

    with pytest.raises(ChatBusyError):
        await deletion

    assert [message.id for message in repository.get_messages(chat.id)] == [
        *original_message_ids,
        appended.id,
    ]


@pytest.mark.asyncio
async def test_command_turn_persists_request_and_response_without_runtime(
    service,
) -> None:
    _, repository, runtime = service

    class EchoCommand:
        key = "test echo"

        async def execute(
            self,
            payload: str,
            context: CommandContext | None = None,
        ) -> str:
            assert context is not None
            assert context.chat_id > 0
            return f"echo: {payload}"

    registry = CommandRegistry()
    registry.register(EchoCommand())
    chat_service = ChatService(
        runtime,
        repository,
        command_registry=registry,
        agents=(DEFAULT_AGENT,),
    )

    turn = chat_service.start_turn(None, "/test echo hello   world")
    chunks = [chunk async for chunk in chat_service.stream_response(turn)]

    assert chunks == ["echo: hello   world"]
    assert runtime.calls == []

    messages = repository.get_messages(turn.chat_id)
    assert [(message.role, message.content) for message in messages] == [
        ("user", "/test echo hello   world"),
        ("assistant", "echo: hello   world"),
    ]


@pytest.mark.asyncio
async def test_unknown_slash_command_is_processed_by_runtime(service) -> None:
    chat_service, repository, runtime = service

    turn = chat_service.start_turn(None, "/unknown foo test")
    chunks = [chunk async for chunk in chat_service.stream_response(turn)]

    assert chunks == ["Hallo ", "Flo"]
    assert len(runtime.calls) == 1
    assert_runtime_context(runtime.calls[0], [{"role": "user", "content": "/unknown foo test"}])

    messages = repository.get_messages(turn.chat_id)
    assert [(message.role, message.content) for message in messages] == [
        ("user", "/unknown foo test"),
        ("assistant", "Hallo Flo"),
    ]


@pytest.mark.asyncio
async def test_incomplete_slash_command_is_processed_by_runtime(service) -> None:
    chat_service, repository, runtime = service

    turn = chat_service.start_turn(None, "/unknown")
    chunks = [chunk async for chunk in chat_service.stream_response(turn)]

    assert chunks == ["Hallo ", "Flo"]
    assert len(runtime.calls) == 1
    assert_runtime_context(runtime.calls[0], [{"role": "user", "content": "/unknown"}])

    messages = repository.get_messages(turn.chat_id)
    assert [(message.role, message.content) for message in messages] == [
        ("user", "/unknown"),
        ("assistant", "Hallo Flo"),
    ]


@pytest.mark.asyncio
async def test_default_agent_system_prompt_precedes_persisted_context(service) -> None:
    _, repository, runtime = service
    agent = SimpleNamespace(
        key="default",
        persona="Du bist Frieda.",
        instructions="Antworte kurz.",
    )
    chat_service = ChatService(
        runtime,
        repository,
        agents=(agent,),
    )

    turn = chat_service.start_turn(None, "Hallo")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]

    assert runtime.messages is not None
    assert_runtime_context(
        runtime.messages,
        [{"role": "user", "content": "Hallo"}],
        agent,
    )

@pytest.mark.asyncio
async def test_existing_chat_is_continued_with_persisted_context(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat_with_message(
        "Chat", "user", "Erste Frage", agent_id=1
    )
    repository.add_message(chat.id, "assistant", "Erste Antwort")

    turn = chat_service.start_turn(chat.id, "Zweite Frage")
    chunks = [chunk async for chunk in chat_service.stream_response(turn)]

    assert chunks == ["Hallo ", "Flo"]
    assert_runtime_context(
        runtime.calls[0],
        [
            {"role": "user", "content": "Erste Frage"},
            {"role": "assistant", "content": "Erste Antwort"},
            {"role": "user", "content": "Zweite Frage"},
        ],
    )


@pytest.mark.asyncio
async def test_auto_title_is_generated_after_second_roundtrip(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat_with_message(
        "New 2026-09-07 12:00:00", "user", "Hallo", agent_id=1
    )
    repository.add_message(chat.id, "assistant", "Hallo Flo")

    runtime.chunks = ["Persistenz", " mit SQLite"]

    turn = chat_service.start_turn(chat.id, "Wie speichern wir Chats?")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]

    assert len(runtime.calls) == 1

    await chat_service.finalize_turn(turn)

    loaded = repository.get_chat(chat.id)
    assert loaded is not None
    assert loaded.title == "Persistenz mit SQLite"
    assert len(runtime.calls) == 2


@pytest.mark.asyncio
async def test_finalize_schedules_compression_without_waiting_for_it(service) -> None:
    chat_service, repository, runtime = service
    started = asyncio.Event()
    release = asyncio.Event()

    class BlockingCompression:
        async def compress_if_needed(self, chat_id: int) -> None:
            assert chat_id > 0
            started.set()
            await release.wait()

    chat_service = ChatService(
        runtime,
        repository,
        compression_service=BlockingCompression(),  # type: ignore[arg-type]
        agents=(DEFAULT_AGENT,),
    )
    turn = chat_service.start_turn(None, "Hallo")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]

    await chat_service.finalize_turn(turn)
    await asyncio.wait_for(started.wait(), timeout=0.1)
    release.set()


@pytest.mark.asyncio
async def test_manual_title_prevents_auto_title_generation(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat_with_message(
        "New 2026-09-07 12:00:00", "user", "Hallo", agent_id=1
    )
    repository.add_message(chat.id, "assistant", "Hallo Flo")
    repository.rename_chat(chat.id, "Mein Titel")

    turn = chat_service.start_turn(chat.id, "Zweite Frage")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]
    await chat_service.finalize_turn(turn)

    loaded = repository.get_chat(chat.id)
    assert loaded is not None
    assert loaded.title == "Mein Titel"
    assert len(runtime.calls) == 1


@pytest.mark.asyncio
async def test_failed_auto_title_is_retried_after_next_turn(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat_with_message(
        "New 2026-09-07 12:00:00", "user", "Hallo", agent_id=1
    )
    repository.add_message(chat.id, "assistant", "Hallo Flo")

    call_count = 0

    async def failing_title_stream(messages):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            yield "Zweite Antwort"
            return
        raise RuntimeError("title generation failed")
        yield

    runtime.generate_text_stream = failing_title_stream

    turn = chat_service.start_turn(chat.id, "Zweite Frage")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]
    await chat_service.finalize_turn(turn)

    loaded = repository.get_chat(chat.id)
    assert loaded is not None
    assert loaded.title == "New 2026-09-07 12:00:00"

    retry_runtime = FakeRuntime()
    runtime.generate_text_stream = retry_runtime.generate_text_stream
    third_turn = chat_service.start_turn(chat.id, "Dritte Frage")
    _ = [chunk async for chunk in chat_service.stream_response(third_turn)]
    await chat_service.finalize_turn(third_turn)

    loaded = repository.get_chat(chat.id)
    assert loaded is not None
    assert loaded.title == "Hallo Flo"
    prompt = retry_runtime.messages[0]["content"]
    assert "user: Hallo" in prompt
    assert "user: Zweite Frage" in prompt
    assert "Dritte Frage" not in prompt


def test_unknown_chat_is_rejected_before_streaming(service) -> None:
    chat_service, _, _ = service

    with pytest.raises(ChatNotFoundError):
        chat_service.start_turn(999, "Hallo")


def test_terminal_compression_error_rejects_before_persisting_user_message(
    service,
) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat("Chat", agent_id=1)
    assert repository.set_compression_error_if_version(
        chat.id,
        expected_version=0,
        error_code="chat_context_compression_failed",
    )

    with pytest.raises(ChatCompressionFailedError, match="chat_context_compression_failed"):
        chat_service.start_turn(chat.id, "Weiter")

    assert repository.get_messages(chat.id) == []


@pytest.mark.asyncio
async def test_contextless_task_ignores_persisted_compression_error(service) -> None:
    chat_service, repository, runtime = service
    chat_service._model_key_provider = lambda: "qwen"
    chat = repository.create_chat_with_message("Chat", "user", "Old context", agent_id=1)
    assert repository.set_compression_error_if_version(
        chat.id, expected_version=0, error_code="chat_context_compression_failed"
    )

    await chat_service.execute_task(
        chat.id, "Current task", use_context=False,
        source_task_id=None, source_task_name="Task",  # type: ignore[arg-type]
    )

    assert_runtime_context(runtime.messages, [{"role": "user", "content": "Current task"}])
    assert repository.get_chat(chat.id).model_key == "qwen"


@pytest.mark.asyncio
async def test_contextual_task_keeps_compression_error_behavior(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat("Chat", agent_id=1)
    assert repository.set_compression_error_if_version(
        chat.id, expected_version=0, error_code="chat_context_compression_failed"
    )

    with pytest.raises(ChatCompressionFailedError, match="chat_context_compression_failed"):
        await chat_service.execute_task(
            chat.id, "Current task", use_context=True,
            source_task_id=None, source_task_name="Task",  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_runtime_failure_keeps_user_without_partial_assistant(service) -> None:
    chat_service, repository, runtime = service

    async def failing_stream(messages):
        del messages
        yield "Teilantwort"
        raise RuntimeError("runtime failed")

    runtime.generate_text_stream = failing_stream

    turn = chat_service.start_turn(None, "Hallo")

    with pytest.raises(RuntimeError):
        _ = [chunk async for chunk in chat_service.stream_response(turn)]

    messages = repository.get_messages(turn.chat_id)
    assert [(message.role, message.content) for message in messages] == [
        ("user", "Hallo"),
    ]


@pytest.mark.asyncio
async def test_model_context_contains_all_uncompressed_messages(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat_with_message(
        "Chat", "user", "Message 0", agent_id=1
    )

    for index in range(1, 100):
        repository.add_message(chat.id, "assistant", f"Message {index}")

    turn = chat_service.start_turn(chat.id, "Message 100")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]

    assert runtime.messages is not None
    assert len(runtime.messages) == 103
    assert runtime.messages[0]["content"].startswith("Aktuelles Datum und Uhrzeit: ")
    assert runtime.messages[2]["content"] == "Message 0"
    assert runtime.messages[-1]["content"] == "Message 100"


def test_follow_up_context_includes_only_context_relevant_tool_results(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Suche Avalon", agent_id=1)
    repository.add_technical_message(
        chat.id,
        type="tool_result",
        tool="web.search",
        display=True,
        context=True,
        messages='{"result":[{"url":"https://example.test/avalon"}]}',
    )
    repository.add_technical_message(
        chat.id,
        type="progress",
        tool=None,
        display=True,
        context=False,
        messages='["Suche läuft"]',
    )
    repository.add_message(chat.id, "assistant", "Avalon gefunden.")

    turn = chat_service.start_turn(chat.id, "Wie lautet die URL?")

    assert [message["role"] for message in turn.messages[2:]] == [
        "user", "tool", "assistant", "user"
    ]
    assert turn.messages[3] == {
        "role": "tool",
        "content": (
            "Persistierte MCP-Tool-Response von web.search:\n"
            '{"result":[{"url":"https://example.test/avalon"}]}'
        ),
    }


def test_follow_up_context_preserves_multiple_tool_result_positions(service) -> None:
    chat_service, repository, _ = service
    chat = repository.create_chat_with_message("Chat", "user", "Erste Suche", agent_id=1)
    repository.add_technical_message(
        chat.id, type="tool_result", tool="web.search", display=False, context=True,
        messages='{"url":"https://example.test/one"}',
    )
    repository.add_message(chat.id, "assistant", "Erstes Ergebnis.")
    repository.add_message(chat.id, "user", "Zweite Suche")
    repository.add_technical_message(
        chat.id, type="tool_result", tool="web.search", display=False, context=True,
        messages='{"url":"https://example.test/two"}',
    )
    repository.add_message(chat.id, "assistant", "Zweites Ergebnis.")

    turn = chat_service.start_turn(chat.id, "Nenne beide URLs.")

    assert [message["content"] for message in turn.messages[2:]] == [
        "Erste Suche",
        "Persistierte MCP-Tool-Response von web.search:\n{\"url\":\"https://example.test/one\"}",
        "Erstes Ergebnis.",
        "Zweite Suche",
        "Persistierte MCP-Tool-Response von web.search:\n{\"url\":\"https://example.test/two\"}",
        "Zweites Ergebnis.",
        "Nenne beide URLs.",
    ]


@pytest.mark.asyncio
async def test_assistant_messages_preserve_agent_id_across_agent_invites(
    tmp_path: Path,
) -> None:
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    session_factory = create_session_factory(engine)
    repository = ChatRepository(session_factory)

    try:
        with session_factory() as session:
            default_agent = session.scalar(select(Agent).where(Agent.key == "default"))
            assert default_agent is not None
            default_agent_id = default_agent.id

            hedwig = Agent(key="hedwig", name="Hedwig", icon="🦉")
            session.add(hedwig)
            session.commit()
            session.refresh(hedwig)
            hedwig_id = hedwig.id

        runtime = FakeRuntime(["Antwort"])
        registry = CommandRegistry()
        registry.register(AgentInviteCommand(repository, (DEFAULT_AGENT, HEDWIG_AGENT)))

        chat_service = ChatService(
            runtime,
            repository,
            command_registry=registry,
            agents=(DEFAULT_AGENT, HEDWIG_AGENT),
        )

        # Turn 1: user sends "Frage 1" with default agent
        turn_1 = chat_service.start_turn(None, "Frage 1")
        _ = [chunk async for chunk in chat_service.stream_response(turn_1)]

        # Turn 2: invite hedwig
        turn_2 = chat_service.start_turn(turn_1.chat_id, "/agent invite hedwig")
        _ = [chunk async for chunk in chat_service.stream_response(turn_2)]

        # Turn 3: user sends "Frage 2" with hedwig
        turn_3 = chat_service.start_turn(turn_1.chat_id, "Frage 2")
        _ = [chunk async for chunk in chat_service.stream_response(turn_3)]

        messages = repository.get_messages(turn_1.chat_id)
        assert len(messages) == 6
        assert messages[0].role == "user"
        assert messages[0].agent_id is None
        assert messages[1].role == "assistant"
        assert messages[1].agent_id == default_agent_id
        assert messages[2].role == "user"
        assert messages[2].agent_id is None
        assert messages[3].role == "assistant"
        assert messages[3].agent_id == hedwig_id
        assert messages[4].role == "user"
        assert messages[4].agent_id is None
        assert messages[5].role == "assistant"
        assert messages[5].agent_id == hedwig_id
    finally:
        engine.dispose()


if __name__ == "__main__":
    # Führt alle Tests in genau dieser Datei aus (__file__)
    pytest.main([__file__, "-v", "-s"])


def test_start_turn_creates_new_chat_with_explicit_agent_key(tmp_path) -> None:
    from avalon.backend.persistence.database import create_database_engine, create_session_factory
    from avalon.backend.persistence.migrations import run_migrations
    from avalon.backend.persistence.models import Agent
    from avalon.backend.persistence.chat_repository import ChatRepository
    from avalon.backend.services.chat import ChatService

    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    with factory() as session:
        session.add(Agent(key="deejane", name="DeeJane", icon=""))
        session.commit()

    repository = ChatRepository(factory)
    deejane = SimpleNamespace(
        key="deejane", name="DeeJane", persona="", instructions="",
    )
    service = ChatService(FakeRuntime(), repository, agents=(deejane,))
    turn = service.start_turn(None, "Hallo", "deejane")

    assert repository.get_chat(turn.chat_id).agent.key == "deejane"
    engine.dispose()


def test_start_turn_ignores_agent_key_for_existing_chat(tmp_path) -> None:
    from avalon.backend.persistence.database import create_database_engine, create_session_factory
    from avalon.backend.persistence.migrations import run_migrations
    from avalon.backend.persistence.models import Agent
    from avalon.backend.persistence.chat_repository import ChatRepository
    from avalon.backend.services.chat import ChatService

    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    with factory() as session:
        session.add(Agent(key="deejane", name="DeeJane", icon=""))
        session.commit()

    repository = ChatRepository(factory)
    deejane = SimpleNamespace(key="deejane", name="DeeJane", persona="", instructions="")
    service = ChatService(FakeRuntime(), repository, agents=(deejane,))
    chat = repository.create_chat("Existing", agent_id=2)
    service.start_turn(chat.id, "Weiter", "unknown")

    assert repository.get_chat(chat.id).agent.key == "deejane"
    engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("think_mode", [True, False, None])
async def test_successful_turn_persists_model_settings(service, think_mode) -> None:
    from dataclasses import replace

    chat_service, repository, _ = service
    chat_service._model_key_provider = lambda: "qwen"
    turn = replace(chat_service.start_turn(None, "Hallo", think_mode=think_mode), think_mode=think_mode)
    created = repository.get_chat(turn.chat_id)
    assert (created.model_key, created.think_mode) == ("qwen", think_mode)
    _ = [chunk async for chunk in chat_service.stream_response(turn)]
    chat = repository.get_chat(turn.chat_id)
    assert (chat.model_key, chat.think_mode) == ("qwen", think_mode)


@pytest.mark.asyncio
async def test_auto_decides_for_each_turn_without_persisting_decision(service, monkeypatch) -> None:
    from dataclasses import replace
    from unittest.mock import AsyncMock
    from avalon.backend.services import chat as chat_module

    chat_service, repository, runtime = service
    chat_service._model_key_provider = lambda: "qwen"
    decide = AsyncMock(side_effect=[True, False])
    monkeypatch.setattr(chat_module, "get_models_config", lambda: None)
    monkeypatch.setattr(chat_module, "ThinkModeDecision", lambda _: SimpleNamespace(decide=decide))
    modes = []

    async def generate(messages, **kwargs):
        modes.append(kwargs["think"])
        yield "Ein Plan"

    runtime.generate_text_stream = generate
    turn = replace(chat_service.start_turn(None, "Erstelle einen Plan", think_mode="auto"), think_mode="auto")
    assert repository.get_chat(turn.chat_id).think_mode is None
    _ = [chunk async for chunk in chat_service.stream_response(turn)]
    turn = replace(chat_service.start_turn(turn.chat_id, "Umsetzen", think_mode="auto"), think_mode="auto")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]

    assert modes == [True, False]
    assert decide.await_args_list[0].args == ("Erstelle einen Plan", None)
    assert decide.await_args_list[1].args == ("Umsetzen", ("Erstelle einen Plan", "Ein Plan"))
    assert repository.get_chat(turn.chat_id).think_mode is None


@pytest.mark.asyncio
async def test_auto_preserves_prior_explicit_setting(service, monkeypatch) -> None:
    from dataclasses import replace
    from unittest.mock import AsyncMock
    from avalon.backend.services import chat as chat_module

    chat_service, repository, _ = service
    chat_service._model_key_provider = lambda: "qwen"
    chat = repository.create_chat("Chat", model_key="default", think_mode=False)
    monkeypatch.setattr(chat_module, "get_models_config", lambda: None)
    monkeypatch.setattr(chat_module, "ThinkModeDecision", lambda _: SimpleNamespace(decide=AsyncMock(return_value=True)))
    turn = replace(chat_service.start_turn(chat.id, "Hallo", think_mode="auto"), think_mode="auto")
    _ = [chunk async for chunk in chat_service.stream_response(turn)]
    saved = repository.get_chat(chat.id)
    assert (saved.model_key, saved.think_mode) == ("qwen", False)


@pytest.mark.asyncio
async def test_auto_analysis_failure_stops_answer_generation(service, monkeypatch) -> None:
    from dataclasses import replace
    from unittest.mock import AsyncMock
    from avalon.backend.services import chat as chat_module

    chat_service, repository, runtime = service
    monkeypatch.setattr(chat_module, "get_models_config", lambda: None)
    monkeypatch.setattr(chat_module, "ThinkModeDecision", lambda _: SimpleNamespace(
        decide=AsyncMock(side_effect=RuntimeError("analysis failed")),
    ))
    turn = replace(chat_service.start_turn(None, "Hallo", think_mode="auto"), think_mode="auto")
    with pytest.raises(RuntimeError, match="analysis failed"):
        _ = [chunk async for chunk in chat_service.stream_response(turn)]
    assert runtime.calls == []
    assert repository.get_chat(turn.chat_id).think_mode is None


@pytest.mark.asyncio
async def test_scheduled_prompt_with_auto_resolves_before_generation(service, monkeypatch) -> None:
    from unittest.mock import AsyncMock
    from avalon.backend.services import chat as chat_module

    chat_service, repository, runtime = service
    chat_service._model_key_provider = lambda: "qwen"
    chat = repository.create_chat("Task", model_key="default", think_mode=False)
    decide = AsyncMock(return_value=True)
    monkeypatch.setattr(chat_module, "get_models_config", lambda: None)
    monkeypatch.setattr(chat_module, "ThinkModeDecision", lambda _: SimpleNamespace(decide=decide))
    modes = []

    async def generate(messages, **kwargs):
        modes.append(kwargs["think"])
        yield "Erledigt"

    runtime.generate_text_stream = generate
    await chat_service.execute_task(chat.id, "Aufgabe", use_context=False,
                                    source_task_id=None, source_task_name="Task", think_mode="auto")
    decide.assert_awaited_once_with("Aufgabe", None)
    assert modes == [True]
    assert repository.get_chat(chat.id).think_mode is False


@pytest.mark.asyncio
async def test_failed_turn_preserves_previous_model_settings(service) -> None:
    chat_service, repository, runtime = service
    chat = repository.create_chat("Chat")
    repository.add_message(chat.id, "assistant", "Vorher", model_key="default", think_mode=False)
    chat_service._model_key_provider = lambda: "qwen"
    turn = chat_service.start_turn(chat.id, "Hallo")

    async def fail(*args, **kwargs):
        yield "Teilantwort"
        raise RuntimeError("inference failed")

    runtime.generate_text_stream = fail
    with pytest.raises(RuntimeError, match="inference failed"):
        _ = [chunk async for chunk in chat_service.stream_response(turn)]
    saved = repository.get_chat(chat.id)
    assert (saved.model_key, saved.think_mode) == ("default", False)
