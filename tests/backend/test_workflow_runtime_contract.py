"""Contract tests for persisted workflow runtime updates."""

import asyncio
from types import SimpleNamespace

from fastapi import HTTPException

from avalon.backend.api.routes.workflows import create_agent_message, update_runtime
from avalon.shared.api_schemas import WorkflowAgentMessageRequest, WorkflowRuntimeUpdateRequest
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.workflow_execution_repository import WorkflowExecutionRepository
from avalon.backend.services.workflow_events import get_workflow_event_manager
from avalon.backend.services.chat_events import get_chat_event_manager


def test_agent_updates_own_workflow_progress_and_publishes_only_real_change(tmp_path) -> None:
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    repository = WorkflowExecutionRepository(factory)
    chat = ChatRepository(factory).create_chat("Workflow")
    execution = repository.create(chat.id, "turn-1", "morning-news")
    events = get_workflow_event_manager()
    queue = events.subscribe()

    async def request(payload: dict, agent_id: int | None) -> int:
        try:
            await update_runtime(
                execution.id,
                WorkflowRuntimeUpdateRequest.model_validate(payload),
                SimpleNamespace(scope={"avalon.agent_id": agent_id}),
                repository,
            )
        except HTTPException as exc:
            return exc.status_code
        return 200

    try:
        async def scenario() -> None:
            assert await request({"progress_content": ["Quelle geladen"]}, chat.agent_id) == 200
            event = queue.get_nowait()
            assert event.id == execution.id
            assert event.progress_content == ["Quelle geladen"]
            assert await request({"progress_content": ["Quelle geladen"]}, chat.agent_id) == 200
            assert queue.empty()
            assert await request({"state": "completed"}, 999) == 401

        asyncio.run(scenario())
        assert repository.get(execution.id).progress_message.messages == '["Quelle geladen"]'
    finally:
        events.unsubscribe(queue)
        engine.dispose()


def test_workflow_agent_message_persists_and_notifies_only_for_owned_running_execution(tmp_path) -> None:
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chat_repository = ChatRepository(factory)
    repository = WorkflowExecutionRepository(factory)
    chat = chat_repository.create_chat("Workflow")
    execution = repository.create(chat.id, "turn-1", "morning-news")
    events = get_chat_event_manager()

    async def scenario() -> None:
        queue = events.subscribe()
        try:
            await create_agent_message(
                execution.id,
                WorkflowAgentMessageRequest(message="Fertig."),
                SimpleNamespace(scope={"avalon.agent_id": chat.agent_id}),
                repository,
                chat_repository,
            )
            assert (await queue.get()) is None
        finally:
            events.unsubscribe(queue)

    try:
        asyncio.run(scenario())
        messages = chat_repository.get_text_messages(chat.id)
        assert [(message.role, message.content, message.agent_id) for message in messages] == [
            ("assistant", "Fertig.", chat.agent_id),
        ]

        async def rejected(agent_id: int | None, execution_id: int = execution.id) -> int:
            try:
                await create_agent_message(
                    execution_id,
                    WorkflowAgentMessageRequest(message="Nicht speichern."),
                    SimpleNamespace(scope={"avalon.agent_id": agent_id}),
                    repository,
                    chat_repository,
                )
            except HTTPException as exc:
                return exc.status_code
            return 204

        assert asyncio.run(rejected(None)) == 401
        assert asyncio.run(rejected(chat.agent_id + 1)) == 403
        assert asyncio.run(rejected(999, execution.id + 1)) == 404
        get_chat = chat_repository.get_chat
        chat_repository.get_chat = lambda _chat_id: None
        assert asyncio.run(rejected(chat.agent_id)) == 404
        chat_repository.get_chat = get_chat
        repository.update(execution.id, state="completed", progress_content=None, has_progress=False)
        assert asyncio.run(rejected(chat.agent_id)) == 409
        assert len(chat_repository.get_text_messages(chat.id)) == 1
    finally:
        engine.dispose()
