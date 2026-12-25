"""Behavioral tests for deferred tool-result summaries."""

import json
import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.inference_queue import InferenceTurn
from avalon.backend.services.markdown_chunker import MarkdownChunker
from avalon.backend.services.text_limits import limit_characters, limit_words
from avalon.backend.services.tool_summary import ToolSummaryService
import avalon.backend.services.tool_summary as summary_module


@pytest.fixture
def repository(tmp_path):
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    try:
        yield ToolCallRepository(create_session_factory(engine), tmp_path / "tool_calls")
    finally:
        engine.dispose()


class Runtime:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    async def generate_text_messages(self, messages, *, think_mode=None, output_json_schema=None):
        self.calls.append((messages, think_mode, output_json_schema))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def test_markdown_chunker_uses_token_estimate():
    chunks = MarkdownChunker(5).chunk("alpha beta gamma delta epsilon")
    assert len(chunks) > 1
    assert all(max(1, len(chunk) // 3) <= 5 for chunk in chunks)
    assert " ".join(chunks) == "alpha beta gamma delta epsilon"


def test_limits_backwalk_or_cut_at_the_limit():
    assert limit_characters("1234567.90abcdef", 10, 0.3) == "1234567."
    assert limit_characters("1234567890abcdef", 10, 0.2) == "1234567890"
    assert limit_words("one two three. four five six", 5, 0.6) == "one two three."
    assert limit_words("one two three four five six", 5, 0.2) == "one two three four five"


@pytest.mark.asyncio
async def test_deferred_summary_uses_chunks_originating_runtime_and_writes_files(repository, monkeypatch):
    monkeypatch.setattr(summary_module, "settings", replace(summary_module.settings, tool_summary_chunk_tokens=5))
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "alpha beta gamma delta epsilon")
    runtime = Runtime([json.dumps(["fact one"]), json.dumps(["fact two"])])
    turn = InferenceTurn("turn", runtime=runtime, think_mode=True)
    service = ToolSummaryService(repository)
    service.defer(result, turn)
    assert runtime.calls == []
    turn.runtime = Runtime([])
    turn.think_mode = False
    await turn.finish()

    stored = repository.get_result(result.id)
    assert Path(stored.summary_file).read_text() == "- fact one\n- fact two"
    assert Path(stored.lead_file).read_text() == "- fact one\n- fact two"
    assert Path(stored.summary_file).name == f"{result.ext_id} - summary.md"
    assert all(call[1] is True and call[2] == {"type": "array", "items": {"type": "string"}} for call in runtime.calls)
    assert "- fact one" in runtime.calls[1][0][1]["content"]


def test_standalone_mcp_captures_current_model_when_registering(repository, monkeypatch):
    model = SimpleNamespace(think_mode=True)
    state = SimpleNamespace(current_llm=model, think_support=True)
    monkeypatch.setattr(summary_module, "get_avalon_state", lambda: state)
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "source")
    turn = InferenceTurn("turn")
    ToolSummaryService(repository).defer(result, turn)
    state.current_llm = SimpleNamespace(think_mode=False)
    assert turn.runtime._model is model
    assert turn.think_mode is True


@pytest.mark.asyncio
async def test_summary_retries_then_uses_full_content_fallback(repository, caplog):
    content = " ".join(["word"] * 989 + ["end."] + ["word"] * 20)
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", content)
    runtime = Runtime([RuntimeError("failure")] * 3 + ['["lead"]'])
    with caplog.at_level(logging.WARNING):
        await ToolSummaryService(repository).process(result.id, runtime, False)
    stored = repository.get_result(result.id)
    assert Path(stored.summary_file).read_text() == " ".join(["word"] * 989 + ["end."])
    assert Path(stored.lead_file).read_text() == "lead"
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == 2
    assert any(record.levelno == logging.ERROR and record.exc_info for record in caplog.records)


@pytest.mark.asyncio
async def test_invalid_structured_output_is_retried(repository, caplog):
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "source")
    runtime = Runtime(['{"wrong": "shape"}', '["valid fact"]'])
    with caplog.at_level(logging.WARNING):
        await ToolSummaryService(repository).process(result.id, runtime, None)
    stored = repository.get_result(result.id)
    assert Path(stored.summary_file).read_text() == "- valid fact"
    assert len(runtime.calls) == 2
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == 1


@pytest.mark.asyncio
async def test_lead_retries_then_falls_back_to_first_hundred_words(repository, caplog):
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "source")
    long_point = " ".join(["word"] * 89 + ["end."] + ["word"] * 20)
    runtime = Runtime([json.dumps([long_point])] + [ValueError("invalid")] * 3)
    with caplog.at_level(logging.WARNING):
        await ToolSummaryService(repository).process(result.id, runtime, None)
    stored = repository.get_result(result.id)
    assert Path(stored.lead_file).read_text() == "- " + " ".join(["word"] * 89 + ["end."])
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == 2
    assert any(record.levelno == logging.ERROR and record.exc_info for record in caplog.records)


@pytest.mark.asyncio
async def test_summary_of_exactly_hundred_words_is_its_own_lead(repository):
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "source")
    runtime = Runtime([json.dumps([" ".join(["word"] * 100)])])
    await ToolSummaryService(repository).process(result.id, runtime, None)
    stored = repository.get_result(result.id)
    assert Path(stored.lead_file).read_text() == Path(stored.summary_file).read_text()
    assert len(runtime.calls) == 1


@pytest.mark.asyncio
async def test_summary_stops_after_limit_is_reached(repository, monkeypatch):
    monkeypatch.setattr(summary_module, "settings", replace(
        summary_module.settings, tool_summary_chunk_tokens=5, tool_summary_max_chars=20,
    ))
    result = repository.save_fetch("tavily.extract", "one", "https://example.test", "alpha beta gamma delta epsilon")
    runtime = Runtime([json.dumps(["1234567890123456789012345"])])
    await ToolSummaryService(repository).process(result.id, runtime, None)
    stored = repository.get_result(result.id)
    assert len(Path(stored.summary_file).read_text()) == 20
    assert len(runtime.calls) == 1
