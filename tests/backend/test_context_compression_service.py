"""Compression orchestration with deterministic fake model output."""

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from avalon.backend.config import LlmConfig, settings
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.context_compression import (
    COMPRESSED_CONTEXT_PREFIX,
    EMPTY_COMPRESSED_CONTEXT,
    CompressedContext,
    _fit_to_target_budget,
    estimate_tokens,
    ContextCompressionService,
    _available_compression_chars,
    build_active_context,
    parse_compressed_context,
    serialize_messages,
)


TEST_MODEL = LlmConfig(key="test", base_url="http://localhost", model="test", num_ctx=4_000)


DEFAULT_AGENT = SimpleNamespace(
    key="default",
    persona="Du bist Frieda.",
    instructions="Antworte kurz.",
)


class FakeRuntime:
    def __init__(self, outputs: list[str]) -> None:
        self.outputs = outputs
        self.prompts: list[list[dict[str, str]]] = []
        self.thinking: list[bool | None] = []
        self.schemas: list[dict | None] = []
        self.models: list[LlmConfig | None] = []

    async def generate_text_stream(
        self,
        messages: list[dict[str, str]],
        *,
        think: bool | None = None,
        model: LlmConfig | None = None,
        response_schema: dict | None = None,
    ) -> AsyncIterator[str]:
        self.prompts.append(messages)
        self.thinking.append(think)
        self.models.append(model)
        self.schemas.append(response_schema)
        output = self.outputs.pop(0)
        if output == "RUNTIME_ERROR":
            raise RuntimeError("offline")
        yield output


@pytest.fixture(autouse=True)
def model_lookup(monkeypatch):
    import avalon.backend.state as state_module

    monkeypatch.setattr(state_module, "get_avalon_state", lambda: SimpleNamespace(get_llm=lambda key: TEST_MODEL))


@pytest.fixture
def repository(tmp_path: Path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    try:
        yield ChatRepository(create_session_factory(engine))
    finally:
        engine.dispose()


@pytest.fixture
def compression_settings(monkeypatch):
    import avalon.backend.services.context_compression as compression_module

    configured = replace(
        settings,
        context_compression_trigger_percent=0,
        context_compression_target_percent=25,
        context_compression_acceptance_percent=25,
        context_compression_max_attempts=3,
    )
    monkeypatch.setattr(compression_module, "settings", configured)
    return configured


def add_roundtrips(repository: ChatRepository, count: int) -> int:
    chat = repository.create_chat("Chat", agent_id=1)
    for index in range(count):
        repository.add_message(chat.id, "user", f"Frage {index}")
        repository.add_message(chat.id, "assistant", f"Antwort {index}")
    return chat.id


def compression_service(runtime: FakeRuntime, repository: ChatRepository) -> ContextCompressionService:
    return ContextCompressionService(runtime, repository, agents=(DEFAULT_AGENT,))


@pytest.mark.asyncio
async def test_compression_represents_only_unprotected_old_roundtrips(
    repository: ChatRepository,
    compression_settings,
    caplog,
) -> None:
    chat_id = add_roundtrips(repository, 3)
    runtime = FakeRuntime(['{"summaries":["frueher"],"stars":["Ziel"]}'])

    with caplog.at_level(logging.DEBUG, logger="avalon.backend.services.context_compression"):
        await compression_service(runtime, repository).compress_if_needed(chat_id)

    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert chat.compression_version == 1
    assert chat.compressed_through_seq == 2
    assert parse_compressed_context(chat.compressed_context).summaries == ("frueher",)
    submitted = runtime.prompts[0][1]["content"]
    assert '"seq":1' in submitted
    assert '"seq":2' in submitted
    assert '"seq":3' not in submitted
    protected = repository.get_messages(chat_id)[2:]
    expected_max_chars = _available_compression_chars(protected, DEFAULT_AGENT, TEST_MODEL.num_ctx)
    assert (
        f"max_chars-Budgets bleiben: {expected_max_chars} Zeichen"
        in runtime.prompts[0][0]["content"]
    )
    assert runtime.thinking == [False]
    assert runtime.models == [TEST_MODEL]
    assert runtime.schemas == [{
        "type": "object",
        "properties": {
            "summaries": {"type": "array", "items": {"type": "string"}},
            "stars": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
        },
        "required": ["summaries", "stars"],
        "additionalProperties": False,
    }]
    assert f"starting compression for chat {chat_id}" in caplog.text
    assert f'model response for chat {chat_id}: {{"summaries":["frueher"],"stars":["Ziel"]}}' in caplog.text


@pytest.mark.asyncio
async def test_compression_accounts_for_tool_context_without_summarizing_it(repository, compression_settings, tmp_path):
    chat_id = add_roundtrips(repository, 3)
    engine = create_database_engine(tmp_path / "avalon.sqlite")
    try:
        tools = ToolCallRepository(create_session_factory(engine), tmp_path / "tool_calls")
        result = tools.save_fetch("web.httpx_fetch", "key", "https://example.test", "Tool detail content")
        tools.associate(chat_id, result.id, "turn")
        runtime = FakeRuntime(['{"summaries":["frueher"],"stars":[]}'])
        await compression_service(runtime, repository).compress_if_needed(chat_id)

        messages = repository.get_llm_context_messages(chat_id)
        tool_context = repository.get_tool_result_context(chat_id, messages)
        protected = messages[2:]
        budget = _available_compression_chars(protected, DEFAULT_AGENT, TEST_MODEL.num_ctx, tool_context)
        assert f"max_chars-Budgets bleiben: {budget} Zeichen" in runtime.prompts[0][0]["content"]
        assert "Tool detail content" not in runtime.prompts[0][1]["content"]
        chat = repository.get_chat(chat_id)
        context = build_active_context(messages, parse_compressed_context(chat.compressed_context),
                                       chat.compressed_through_seq, DEFAULT_AGENT, tool_context=tool_context)
        assert any("Tool detail content" in item["content"] for item in context)
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_compression_includes_context_relevant_tool_results_only(
    repository: ChatRepository,
    compression_settings,
) -> None:
    chat_id = repository.create_chat("Chat", agent_id=1).id
    repository.add_message(chat_id, "user", "Frage 0")
    repository.add_technical_message(
        chat_id, type="tool_result", tool="web.search", display=False, context=True,
        messages='{"url":"https://example.test/kept"}',
    )
    repository.add_message(chat_id, "assistant", "Antwort 0")
    repository.add_message(chat_id, "user", "Frage 1")
    repository.add_technical_message(
        chat_id, type="progress", tool=None, display=True, context=False,
        messages='["ignoriert"]',
    )
    repository.add_message(chat_id, "assistant", "Antwort 1")
    repository.add_message(chat_id, "user", "Frage 2")
    repository.add_message(chat_id, "assistant", "Antwort 2")
    runtime = FakeRuntime(['{"summaries":["frueher"],"stars":[]}'])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    submitted = runtime.prompts[0][1]["content"]
    assert '"tool":"web.search"' in submitted
    assert "https://example.test/kept" in submitted
    assert "ignoriert" not in submitted
    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert chat.compressed_through_seq == 3
    active = build_active_context(
        repository.get_llm_context_messages(chat_id),
        parse_compressed_context(chat.compressed_context),
        chat.compressed_through_seq,
        DEFAULT_AGENT,
    )
    assert "https://example.test/kept" not in serialize_messages(active)


@pytest.mark.asyncio
async def test_tool_result_inside_protected_roundtrip_uses_contiguous_suffix(
    repository: ChatRepository,
    monkeypatch,
) -> None:
    import avalon.backend.services.context_compression as compression_module

    monkeypatch.setattr(
        compression_module,
        "settings",
        replace(
            settings,
            context_compression_trigger_percent=0,
            context_compression_target_percent=25,
            context_compression_acceptance_percent=25,
            context_compression_max_attempts=3,
        ),
    )
    chat_id = repository.create_chat("Chat", agent_id=1).id
    repository.add_message(chat_id, "user", "Frage 0")
    repository.add_message(chat_id, "assistant", "Antwort 0")
    repository.add_message(chat_id, "user", "Frage 1")
    repository.add_technical_message(
        chat_id, type="tool_result", tool="web.search", display=False, context=True,
        messages='{"url":"https://example.test/protected"}',
    )
    repository.add_message(chat_id, "assistant", "Antwort 1")
    repository.add_message(chat_id, "user", "Frage 2")
    repository.add_message(chat_id, "assistant", "Antwort 2")
    oversized_stars = '{"summaries":[],"stars":["' + ("x" * 4_000) + '"]}'
    runtime = FakeRuntime([oversized_stars, '{"summaries":["alt"],"stars":[]}'])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    first_source = json.loads(runtime.prompts[0][1]["content"])["messages"]
    retry_source = json.loads(runtime.prompts[1][1]["content"])["messages"]
    retained = [
        message
        for message in repository.get_llm_context_messages(chat_id)
        if message.seq >= 3
    ]
    expected_max_chars = _available_compression_chars(retained, DEFAULT_AGENT, TEST_MODEL.num_ctx)
    assert (
        f"max_chars-Budgets bleiben: {expected_max_chars} Zeichen"
        in runtime.prompts[0][0]["content"]
    )
    assert [message["seq"] for message in first_source] == [1, 2]
    assert [message["seq"] for message in retry_source] == list(range(1, 8))
    assert retry_source[3] == {
        "seq": 4,
        "role": "tool",
        "tool": "web.search",
        "content": '{"url":"https://example.test/protected"}',
    }
    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert chat.compressed_through_seq == 7
    active = build_active_context(
        repository.get_llm_context_messages(chat_id),
        parse_compressed_context(chat.compressed_context),
        chat.compressed_through_seq,
        DEFAULT_AGENT,
    )
    assert "https://example.test/protected" not in serialize_messages(active)


@pytest.mark.asyncio
async def test_compressor_receives_recalculated_budget_after_protected_retry(
    repository: ChatRepository,
    monkeypatch,
) -> None:
    import avalon.backend.services.context_compression as compression_module

    monkeypatch.setattr(
        compression_module,
        "settings",
        replace(
            settings,
            context_compression_trigger_percent=0,
            context_compression_target_percent=3.75,
            context_compression_acceptance_percent=3.75,
            context_compression_max_attempts=3,
        ),
    )
    chat_id = add_roundtrips(repository, 3)
    output = '{"summaries":[],"stars":["' + ("x" * 300) + '"]}'
    runtime = FakeRuntime([output, output, output])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    messages = repository.get_messages(chat_id)
    normal_max_chars = _available_compression_chars(messages[2:], DEFAULT_AGENT, TEST_MODEL.num_ctx)
    fallback_max_chars = _available_compression_chars([], DEFAULT_AGENT, TEST_MODEL.num_ctx)
    assert normal_max_chars < fallback_max_chars
    assert len(runtime.prompts) == 3
    assert (
        f"max_chars-Budgets bleiben: {normal_max_chars} Zeichen"
        in runtime.prompts[0][0]["content"]
    )
    assert (
        f"max_chars-Budgets bleiben: {fallback_max_chars} Zeichen"
        in runtime.prompts[1][0]["content"]
    )


@pytest.mark.asyncio
async def test_context_at_or_below_trigger_does_not_call_compressor(
    repository: ChatRepository,
    monkeypatch,
) -> None:
    import avalon.backend.services.context_compression as compression_module

    monkeypatch.setattr(
        compression_module,
        "settings",
        replace(settings, context_compression_trigger_percent=250),
    )
    chat_id = add_roundtrips(repository, 1)
    runtime = FakeRuntime([])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    assert runtime.prompts == []


@pytest.mark.asyncio
async def test_invalid_results_are_retried_but_do_not_set_terminal_error(
    repository: ChatRepository,
    compression_settings,
) -> None:
    chat_id = add_roundtrips(repository, 3)
    runtime = FakeRuntime(["not json", "not json", "not json"])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert len(runtime.prompts) == 3
    assert chat.compression_version == 0
    assert chat.compression_error_code is None


@pytest.mark.asyncio
async def test_runtime_failure_does_not_change_compression_state(
    repository: ChatRepository,
    compression_settings,
) -> None:
    chat_id = add_roundtrips(repository, 3)
    runtime = FakeRuntime(["RUNTIME_ERROR"])

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert chat.compression_version == 0
    assert chat.compression_error_code is None


@pytest.mark.asyncio
async def test_unfulfillable_star_budget_sets_terminal_error(
    repository: ChatRepository,
    monkeypatch,
) -> None:
    import avalon.backend.services.context_compression as compression_module

    monkeypatch.setattr(
        compression_module,
        "settings",
        replace(
            settings,
            context_compression_trigger_percent=0,
            context_compression_target_percent=0.025,
            context_compression_acceptance_percent=0.025,
            context_compression_max_attempts=3,
        ),
    )
    chat_id = add_roundtrips(repository, 3)
    runtime = FakeRuntime(
        ['{"summaries":[],"stars":["unverzichtbar"]}'] * 3
    )

    await compression_service(runtime, repository).compress_if_needed(chat_id)

    chat = repository.get_chat(chat_id)
    assert chat is not None
    assert chat.compression_error_code == "chat_context_compression_failed"
    assert chat.compression_version == 0


def test_active_context_keeps_compressed_context_and_newer_original_messages(
    repository: ChatRepository,
) -> None:
    chat_id = add_roundtrips(repository, 2)
    messages = repository.get_messages(chat_id)
    compressed = parse_compressed_context(
        '{"summaries":["alte Information"],"stars":[]}'
    )

    context = build_active_context(
        messages, compressed, 2, None, now=datetime(2026, 9, 23, 14, 35)
    )

    assert context[0] == {
        "role": "system",
        "content": "Aktuelles Datum und Uhrzeit: 2026-09-23 14:35 (Europe/Berlin)\nAktueller Ort: München, Deutschland",
    }
    assert context[1]["role"] == "system"
    assert context[1]["content"].startswith(COMPRESSED_CONTEXT_PREFIX)
    assert [(message["role"], message["content"]) for message in context[2:]] == [
        ("user", "Frage 1"),
        ("assistant", "Antwort 1"),
    ]


@pytest.mark.parametrize("num_ctx", [16_384, 32_768])
@pytest.mark.asyncio
async def test_model_relative_trigger_boundary(repository, monkeypatch, num_ctx):
    import avalon.backend.services.context_compression as compression_module
    import avalon.backend.state as state_module

    model = replace(TEST_MODEL, num_ctx=num_ctx)
    monkeypatch.setattr(state_module, "get_avalon_state", lambda: SimpleNamespace(get_llm=lambda key: model))
    chat_id = add_roundtrips(repository, 3)
    runtime = FakeRuntime(["RUNTIME_ERROR"])
    service = compression_service(runtime, repository)
    threshold = num_ctx * 75 // 100
    monkeypatch.setattr(compression_module, "estimate_tokens", lambda value: threshold)
    await service.compress_if_needed(chat_id)
    assert runtime.prompts == []
    monkeypatch.setattr(compression_module, "estimate_tokens", lambda value: threshold + 1)
    await service.compress_if_needed(chat_id)
    assert runtime.models == [model]


def test_acceptance_preserves_summaries_at_limit_and_drops_above(monkeypatch):
    import avalon.backend.services.context_compression as compression_module

    monkeypatch.setattr(compression_module, "settings", settings)
    context = CompressedContext(("important", "less important"), ("star",))
    messages = build_active_context([], context, 1, DEFAULT_AGENT)
    size = estimate_tokens(serialize_messages(messages))
    assert _fit_to_target_budget(context, [], DEFAULT_AGENT, size * 2) == context
    reduced = _fit_to_target_budget(context, [], DEFAULT_AGENT, size * 2 - 1)
    assert reduced.summaries == ("important",)
    assert reduced.stars == context.stars


@pytest.mark.parametrize("num_ctx", [16_384, 32_768])
def test_output_budget_subtracts_fixed_and_protected_context(repository, num_ctx):
    chat_id = add_roundtrips(repository, 1)
    protected = repository.get_llm_context_messages(chat_id)
    fixed = build_active_context([], EMPTY_COMPRESSED_CONTEXT, 0, DEFAULT_AGENT)
    fixed.append({"role": "system", "content": COMPRESSED_CONTEXT_PREFIX})
    fixed.extend({"role": message.role, "content": message.content} for message in protected)
    expected = (num_ctx // 4 - estimate_tokens(serialize_messages(fixed))) * 3
    assert _available_compression_chars(protected, DEFAULT_AGENT, num_ctx) == expected


@pytest.mark.asyncio
async def test_last_inference_model_used_even_when_selection_changes(repository, monkeypatch, compression_settings):
    import avalon.backend.state as state_module

    used_model = replace(TEST_MODEL, key="used", num_ctx=16_384)
    selected_model = replace(TEST_MODEL, key="selected", num_ctx=32_768)
    state = SimpleNamespace(current_llm=selected_model, get_llm=lambda key: {"used": used_model}[key])
    monkeypatch.setattr(state_module, "get_avalon_state", lambda: state)
    chat_id = add_roundtrips(repository, 3)
    repository.add_message(chat_id, "assistant", "response", model_key="used")
    runtime = FakeRuntime(['{"summaries":["history"],"stars":[]}'])
    await compression_service(runtime, repository).compress_if_needed(chat_id)
    assert runtime.models == [used_model]
    protected = repository.get_llm_context_messages(chat_id)[2:]
    budget = _available_compression_chars(protected, DEFAULT_AGENT, used_model.num_ctx)
    assert f"max_chars-Budgets bleiben: {budget} Zeichen" in runtime.prompts[0][0]["content"]


@pytest.mark.asyncio
async def test_rebuild_uses_last_inference_model(repository, monkeypatch, compression_settings):
    import avalon.backend.state as state_module

    model = replace(TEST_MODEL, key="used", num_ctx=16_384)
    monkeypatch.setattr(state_module, "get_avalon_state", lambda: SimpleNamespace(get_llm=lambda key: model if key == "used" else None))
    chat_id = add_roundtrips(repository, 3)
    repository.add_message(chat_id, "assistant", "response", model_key="used")
    runtime = FakeRuntime(['{"summaries":["history"],"stars":[]}'])
    chat = repository.get_chat(chat_id)
    await compression_service(runtime, repository).rebuild_from_original_messages(chat, repository.get_llm_context_messages(chat_id))
    assert runtime.models == [model]
