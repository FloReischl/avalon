"""Backend coverage for persistent agent long-term memory."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event, text

from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.memory_repository import MemoryNotFoundError, MemoryRepository
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.services.memories import MemoryService


def vector(value: float, alternate: float = 0.0) -> list[float]:
    return [value, alternate] + [0.0] * 766


@pytest.fixture
def repository(tmp_path: Path) -> MemoryRepository:
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO agents (id, key, name, icon) VALUES (2, 'other', 'Other', '')"))
    return MemoryRepository(create_session_factory(engine))


def test_create_persists_memory_metadata_and_embedding(repository: MemoryRepository) -> None:
    memory = repository.create(1, "Flo fährt einen Camper.", vector(1), "profile", ["camper"])

    assert memory.id is not None
    assert memory.tags == ["camper"]
    assert memory.created_at == memory.updated_at
    assert repository.search(1, vector(1))[0][0].id == memory.id


def test_search_orders_filters_limits_and_isolates_agents(repository: MemoryRepository) -> None:
    for index in range(6):
        repository.create(1, f"Memory {index}", vector(1, index / 10), "a", ["tag", str(index)])
    foreign = repository.create(2, "Foreign", vector(1), "a", ["tag"])

    matches = repository.search(1, vector(1), category="a", tags=["tag"])

    assert len(matches) == 5
    assert all(memory.id != foreign.id for memory, _ in matches)
    assert [similarity for _, similarity in matches] == sorted(
        (similarity for _, similarity in matches), reverse=True
    )
    assert repository.search(1, vector(1), category="missing") == []
    assert repository.search(1, vector(1), tags=["unknown"]) == []
    repository.create(1, "Opposite", vector(-1), tags=["opposite"])
    assert repository.search(1, vector(1), tags=["opposite"]) == []


def test_update_and_delete_are_agent_isolated(repository: MemoryRepository) -> None:
    memory = repository.create(1, "old", vector(1), tags=["old"])
    original_created_at = memory.created_at

    updated = repository.update(1, memory.id, "new", vector(0, 1), tags=["new"])

    assert updated.id == memory.id
    assert updated.created_at == original_created_at
    assert updated.updated_at >= original_created_at
    assert repository.search(1, vector(0, 1), tags=["new"])[0][0].content == "new"
    with pytest.raises(MemoryNotFoundError):
        repository.update(2, memory.id, "foreign", vector(1))
    with pytest.raises(MemoryNotFoundError):
        repository.delete(2, memory.id)
    repository.delete(1, memory.id)
    assert repository.search(1, vector(0, 1)) == []


def test_invalid_embedding_does_not_persist_partial_memory(repository: MemoryRepository) -> None:
    with pytest.raises(ValueError):
        repository.create(1, "not saved", [1.0])

    assert repository.search(1, vector(1)) == []


class FakeEmbeddings:
    async def embed(self, content: str, *, task: str) -> list[float]:
        if content == "failure":
            raise RuntimeError("Ollama unavailable")
        return vector(1)


@pytest.mark.asyncio
async def test_memory_uses_document_and_query_embedding_tasks(repository: MemoryRepository) -> None:
    embeddings = FakeEmbeddings()
    embeddings.embed = AsyncMock(return_value=vector(1))
    service = MemoryService(repository, embeddings)
    memory = await service.create(1, "old")
    await service.search(1, "question")
    await service.update(1, memory.id, "new")
    assert [call.kwargs["task"] for call in embeddings.embed.await_args_list] == ["document", "query", "document"]


@pytest.mark.asyncio
async def test_embedding_failure_leaves_no_partial_memory(repository: MemoryRepository) -> None:
    service = MemoryService(repository, FakeEmbeddings())

    with pytest.raises(RuntimeError, match="Ollama unavailable"):
        await service.create(1, "failure")

    assert repository.search(1, vector(1)) == []


def test_memory_migration_creates_vec_table(repository: MemoryRepository) -> None:
    with repository._session_factory() as session:
        assert session.execute(text("SELECT name FROM sqlite_master WHERE name = 'memory_embeddings'")) .scalar_one() == "memory_embeddings"


def test_update_category_distinguishes_null_from_omission(repository: MemoryRepository) -> None:
    memory = repository.create(1, "category", vector(1), "profile", ["tag"])

    cleared = repository.update(1, memory.id, category=None)
    assert cleared.category is None
    assert cleared.tags == ["tag"]

    repository.update(1, memory.id, category="profile", tags=["changed"])
    unchanged = repository.update(1, memory.id)
    assert unchanged.category == "profile"
    assert unchanged.tags == ["changed"]


@pytest.mark.asyncio
async def test_service_update_distinguishes_null_category_from_omission(repository: MemoryRepository) -> None:
    memory = repository.create(1, "category", vector(1), "profile", ["tag"])
    service = MemoryService(repository, FakeEmbeddings())

    await service.update(1, memory.id, category=None)
    assert repository.get(1, memory.id).category is None

    repository.update(1, memory.id, category="profile")
    await service.update(1, memory.id)
    assert repository.get(1, memory.id).category == "profile"


def _raise_for_statement(repository: MemoryRepository, predicate):
    engine = repository._session_factory.kw["bind"]

    def raise_error(_connection, _cursor, statement, _parameters, _context, _executemany):
        if predicate(statement):
            raise RuntimeError("forced SQLite failure")

    event.listen(engine, "before_cursor_execute", raise_error)
    return engine, raise_error


def _memory_and_embedding_counts(repository: MemoryRepository) -> tuple[int, int]:
    with repository._session_factory() as session:
        return (
            session.execute(text("SELECT count(*) FROM memories")).scalar_one(),
            session.execute(text("SELECT count(*) FROM memory_embeddings")).scalar_one(),
        )


def test_create_rolls_back_when_embedding_insert_fails(repository: MemoryRepository) -> None:
    engine, listener = _raise_for_statement(
        repository, lambda statement: "INSERT INTO memory_embeddings" in statement
    )
    try:
        with pytest.raises(RuntimeError, match="forced SQLite failure"):
            repository.create(1, "not saved", vector(1))
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    assert _memory_and_embedding_counts(repository) == (0, 0)


def test_update_rolls_back_when_memory_update_fails(repository: MemoryRepository) -> None:
    memory = repository.create(1, "old", vector(1), "profile", ["old"])
    engine, listener = _raise_for_statement(
        repository, lambda statement: statement.startswith("UPDATE memories")
    )
    try:
        with pytest.raises(RuntimeError, match="forced SQLite failure"):
            repository.update(1, memory.id, "new", vector(0, 1), "changed", ["new"])
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    persisted = repository.get(1, memory.id)
    assert persisted.content == "old"
    assert persisted.category == "profile"
    assert persisted.tags == ["old"]
    assert repository.search(1, vector(1))[0][0].id == memory.id
    assert _memory_and_embedding_counts(repository) == (1, 1)


def test_delete_rolls_back_when_memory_delete_fails(repository: MemoryRepository) -> None:
    memory = repository.create(1, "saved", vector(1))
    engine, listener = _raise_for_statement(
        repository, lambda statement: statement.startswith("DELETE FROM memories")
    )
    try:
        with pytest.raises(RuntimeError, match="forced SQLite failure"):
            repository.delete(1, memory.id)
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    assert repository.get(1, memory.id).content == "saved"
    assert repository.search(1, vector(1))[0][0].id == memory.id
    assert _memory_and_embedding_counts(repository) == (1, 1)
