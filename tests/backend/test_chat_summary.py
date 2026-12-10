"""Tests for chat summary generation."""

import json
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest

from avalon.backend.config import LlmConfig
from avalon.backend.services import chat_summary


DEFAULT = LlmConfig(key="default", base_url="http://default", model="model", num_ctx=60)


class Runtime:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    async def generate_text_stream(self, messages, *, think, model, response_schema=None):
        self.calls.append((messages[0]["content"], think, model, response_schema))
        yield next(self.responses)


@pytest.fixture(autouse=True)
def models(monkeypatch):
    monkeypatch.setattr(chat_summary, "get_models_config", lambda: SimpleNamespace(llm_models=(DEFAULT,)))


@pytest.mark.asyncio
async def test_summarize_uses_default_and_combines_chronological_batches():
    runtime = Runtime(["Erste Summary", "Zweite Summary", '["Planung", "Projekt"]'])
    messages = [SimpleNamespace(role="user", content="A" * 40), SimpleNamespace(role="assistant", content="B" * 40)]
    result = await chat_summary.ChatSummaryService(runtime).summarize("Titel & Kontext", messages)
    assert result == 'Erste Summary\n\nZweite Summary\n\nTags: ["Planung", "Projekt"]'
    assert all(think is False and model == DEFAULT for _, think, model, _ in runtime.calls)
    assert runtime.calls[0][3] is None
    assert runtime.calls[2][3] == chat_summary.TAG_SCHEMA
    assert "<title>Titel &amp; Kontext</title>" in runtime.calls[0][0]
    assert "nicht Teil der Zusammenfassung" in runtime.calls[0][0]
    assert "<role>user</role>" in runtime.calls[0][0]
    assert "<role>agent</role>" in runtime.calls[1][0]
    assert "Erste Summary\n\nZweite Summary" in runtime.calls[2][0]


@pytest.mark.asyncio
async def test_empty_or_other_roles_produce_empty_summary_without_calls():
    runtime = Runtime([])
    assert await chat_summary.ChatSummaryService(runtime).summarize("Titel", [SimpleNamespace(role="tool", content="x")]) == ""
    assert runtime.calls == []


def test_splitting_preserves_content_and_cdata():
    content = "A" * 30 + "." + "B" * 30 + ".\n\n" + "C]]>" * 2
    batches = chat_summary._message_batches([SimpleNamespace(role="user", content=content)], 100)
    elements = [element for batch in batches for element in ElementTree.fromstring(f"<root>{batch}</root>")]
    assert "".join(element.findtext("content") for element in elements) == content
    assert all(len(batch) <= 100 for batch in batches)


def test_oversized_sentence_is_not_split():
    batches = chat_summary._message_batches([SimpleNamespace(role="user", content="x" * 200)], 100)
    assert len(batches) == 1 and len(batches[0]) > 100


@pytest.mark.asyncio
@pytest.mark.parametrize("tags", ["invalid", json.dumps(list(range(11))), '[1]'])
async def test_invalid_tags_fail(tags):
    runtime = Runtime(["Summary", tags])
    with pytest.raises(ValueError):
        await chat_summary.ChatSummaryService(runtime).summarize("Titel", [SimpleNamespace(role="user", content="Text")])


@pytest.mark.asyncio
async def test_task_continues_after_failure_and_reports_chat_identity(caplog):
    class Repository:
        def __init__(self):
            self.saved = []

        def list_dirty_summaries(self):
            return [(1, "Fehlerchat"), (2, "Guter Chat")]

        def get_summary_snapshot(self, chat_id):
            return ("Fehlerchat" if chat_id == 1 else "Guter Chat", 0, [chat_id])

        def store_summary(self, chat_id, revision, summary):
            self.saved.append((chat_id, revision, summary))

    class Service:
        async def summarize(self, title, messages):
            if messages == [1]:
                raise RuntimeError("LLM failed")
            return "Summary"

    repository = Repository()
    with pytest.raises(RuntimeError, match="1 chat"):
        await chat_summary.summarize_dirty_chats(repository, Service())
    assert repository.saved == [(2, 0, "Summary")]
    assert "Fehlerchat" in caplog.text and "chat 1" in caplog.text


@pytest.mark.asyncio
async def test_task_stops_after_fifth_failure():
    class Repository:
        def list_dirty_summaries(self):
            return [(index, str(index)) for index in range(10)]

        def get_summary_snapshot(self, chat_id):
            return str(chat_id), 0, []

    class Service:
        def __init__(self):
            self.visited = []

        async def summarize(self, title, messages):
            self.visited.append(title)
            raise RuntimeError("failed")

    service = Service()
    with pytest.raises(RuntimeError, match="5 chat"):
        await chat_summary.summarize_dirty_chats(Repository(), service)
    assert service.visited == ["0", "1", "2", "3", "4"]
