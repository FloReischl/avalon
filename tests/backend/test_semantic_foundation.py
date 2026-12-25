"""Checks for model resolution and the semantic-search migration."""

import httpx
import pytest
import sqlite_vec
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from avalon.backend.models_config import ModelsConfig
from avalon.backend.persistence.database import create_database_engine, database_url
from avalon.backend.persistence.migrations import migration_script_location, run_migrations
from avalon.backend.services.embeddings import EmbeddingService


@pytest.mark.asyncio
async def test_embedding_uses_model_key_host_and_keep_alive(monkeypatch):
    config = ModelsConfig.model_validate({"ollama_servers": [
        {"key": "first", "base_url": "http://first", "models": [
            {"key": "default", "model": "chat", "num_ctx": 1024, "tool_support": False, "long_term_memory": False, "visible": True}
        ]},
        {"key": "second", "base_url": "http://second", "models": [
            {"key": "avalon_embeddings", "model": "embed-v2", "num_ctx": 512, "tool_support": False, "long_term_memory": False, "visible": True}
        ]},
    ]})
    calls = []

    async def post(self, url, *, json):
        calls.append((url, json))
        return httpx.Response(200, json={"embeddings": [[1.0] * 768]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    service = EmbeddingService.from_models_config(config)
    assert len(await service.embed("test", task="document")) == 768
    assert len(await service.embed("frage", task="query")) == 768
    assert calls == [
        ("http://second/api/embed", {"model": "embed-v2", "input": "search_document: test", "keep_alive": "15m"}),
        ("http://second/api/embed", {"model": "embed-v2", "input": "search_query: frage", "keep_alive": "15m"}),
    ]


def test_migration_removes_only_memories(tmp_path):
    path = tmp_path / "avalon.sqlite"
    config = Config()
    config.set_main_option("script_location", str(migration_script_location()))
    config.set_main_option("sqlalchemy.url", database_url(path))
    command.upgrade(config, "0025")
    engine = create_database_engine(path)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO chats (id, title, created_at, updated_at, agent_id, next_message_seq, is_summary_dirty) VALUES (9, 'keep', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1, 0, 0)"))
        conn.execute(text("INSERT INTO memories (id, agent_id, content, created_at, updated_at) VALUES (5, 1, 'delete', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        conn.execute(text("INSERT INTO memory_embeddings(rowid, embedding) VALUES (5, :vector)"), {"vector": sqlite_vec.serialize_float32([1.0] * 768)})
    engine.dispose()
    run_migrations(path)
    engine = create_database_engine(path)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM memories")) == 0
        assert conn.scalar(text("SELECT count(*) FROM memory_embeddings")) == 0
        assert conn.scalar(text("SELECT title FROM chats WHERE id = 9")) == "keep"
        assert conn.scalar(text("SELECT count(*) FROM chat_embedding_documents")) == 0
