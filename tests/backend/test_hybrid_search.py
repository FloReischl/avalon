"""Hybrid ranking, filtering and extraction behavior."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from avalon.backend.persistence.chat_embedding_repository import ChatEmbeddingRepository
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.services.chat_embeddings import index_chat_embeddings
from avalon.backend.services.recall_memory import RecallMemoryService
from avalon.backend.services.semantic_search import SemanticSearch, fuse


def test_fusion_counts_each_chat_once_per_ranking():
    scores = fuse([{"chat_id": 1}, {"chat_id": 1}, {"chat_id": 2}], [{"chat_id": 2}])
    assert scores[2] > scores[1]
    assert scores[1] == 1 / 61


@pytest.mark.asyncio
async def test_extraction_retries_and_empty_array(monkeypatch):
    calls = []

    async def post(self, url, *, json):
        calls.append(json)
        result = "invalid" if len(calls) < 3 else "[]"
        return httpx.Response(200, json={"message": {"content": result}}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    model = SimpleNamespace(base_url="http://host", model="extract", num_ctx=4096)
    search = SemanticSearch(SimpleNamespace(model_by_key=lambda _: model), None, None)
    assert await search.extract("Anfrage") == ""
    assert len(calls) == 3
    assert calls[-1]["format"] == {"type": "array", "items": {"type": "string"}}


@pytest.mark.asyncio
async def test_real_index_search_filters_and_recall(tmp_path):
    path = tmp_path / "db.sqlite"
    run_migrations(path)
    factory = create_session_factory(create_database_engine(path))
    chats = ChatRepository(factory)
    index = ChatEmbeddingRepository(factory)
    historical = chats.create_chat_with_message("Solar", "user", "Projekt")
    assistant = chats.add_message(historical.id, "assistant", "Batterie")
    current = chats.create_chat("Current")

    class Embeddings:
        num_ctx = 512
        async def embed(self, _, *, task):
            return [1.0] * 768

    await index_chat_embeddings(index, Embeddings())
    hits = index.search([1.0] * 768, agent_id=current.agent_id, current_chat_id=current.id, since=datetime(2000, 1, 1))
    assert {hit["document_type"] for hit in hits} == {"chat", "turn"}
    assert all(hit["chat_id"] == historical.id for hit in hits)
    assert index.search([-1.0] * 768) == []
    semantic = Mock(extract=AsyncMock(return_value=""), semantic=AsyncMock(return_value=hits))
    results = await RecallMemoryService(chats, semantic).search("meaning", current.id, current.agent_id, datetime(2000, 1, 1))
    assert results[0]["session_id"] == historical.id
    assert results[0]["hits"][0]["messages"][-1]["message_id"] == assistant.id
    semantic.semantic.assert_awaited_once_with("meaning", current_chat_id=current.id, agent_id=current.agent_id, since=datetime(2000, 1, 1))


@pytest.mark.asyncio
async def test_user_search_prioritizes_deterministic_snippet_and_falls_back():
    model = SimpleNamespace(base_url="http://host", model="extract", num_ctx=4096)
    search = SemanticSearch(SimpleNamespace(model_by_key=lambda _: model), None, None)
    search.extract = AsyncMock(return_value="solar")
    search.semantic = AsyncMock(return_value=[
        {"chat_id": 1, "document_type": "turn", "title": "A", "last_message_at": None, "snippet": "semantic"},
        {"chat_id": 2, "document_type": "turn", "title": "B", "last_message_at": None, "snippet": "first message"},
    ])
    repository = Mock()
    repository.search_chats.return_value = [{"chat_id": 1, "title": "A", "last_message_at": None, "snippet": "exact"}]
    results = await search.user_search("search", "relevance", repository)
    assert [(r["chat_id"], r["snippet"]) for r in results] == [(1, "exact"), (2, "first message")]


@pytest.mark.asyncio
async def test_semantic_failure_still_returns_deterministic_results(caplog):
    model = SimpleNamespace(base_url="http://host", model="extract", num_ctx=4096)
    embeddings = SimpleNamespace(embed=AsyncMock(side_effect=RuntimeError("embedding offline")))
    search = SemanticSearch(SimpleNamespace(model_by_key=lambda _: model), embeddings, None)
    search.extract = AsyncMock(return_value="solar")
    repository = Mock()
    repository.search_chats.return_value = [{"chat_id": 1, "title": "A", "last_message_at": None, "snippet": "exact"}]
    assert len(await search.user_search("search", "relevance", repository)) == 1
    embeddings.embed.assert_awaited_once_with("search", task="query")
    assert "embedding offline" in caplog.text
