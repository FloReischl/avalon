"""Transactional persistence and vector search for agent memories."""

from datetime import UTC, datetime

import sqlite_vec
from sqlalchemy import bindparam, column, func, select, table, text
from sqlalchemy.orm import Session, sessionmaker

from avalon.backend.config import settings
from avalon.backend.persistence.models import Memory

memory_embeddings = table(
    "memory_embeddings", column("rowid"), column("embedding")
)

class _Unset:
    pass


_UNSET = _Unset()


class MemoryNotFoundError(LookupError):
    """The requested memory does not belong to the specified agent."""


class MemoryRepository:
    """Store memories and their sqlite-vec embeddings in one transaction."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create(
        self, agent_id: int, content: str, embedding: list[float],
        category: str | None = None, tags: list[str] | None = None,
    ) -> Memory:
        self._validate_content(content)
        self._validate_embedding(embedding)
        now = datetime.now(UTC).replace(tzinfo=None)
        memory = Memory(
            agent_id=agent_id, content=content, category=category,
            tags=tags or [], created_at=now, updated_at=now,
        )
        with self._session_factory.begin() as session:
            session.add(memory)
            session.flush()
            session.execute(
                text("INSERT INTO memory_embeddings(rowid, embedding) VALUES (:id, :embedding)"),
                {"id": memory.id, "embedding": sqlite_vec.serialize_float32(embedding)},
            )
        return memory

    def search(
        self, agent_id: int, embedding: list[float], category: str | None = None,
        tags: list[str] | None = None,
    ) -> list[tuple[Memory, float]]:
        self._validate_embedding(embedding)
        statement = (
            select(
                Memory,
                func.vec_distance_cosine(
                    memory_embeddings.c.embedding, bindparam("embedding")
                ).label("distance"),
            )
            .join_from(Memory, memory_embeddings, Memory.id == memory_embeddings.c.rowid)
            .where(Memory.agent_id == agent_id)
        )
        if category:
            statement = statement.where(Memory.category == category)

        with self._session_factory() as session:
            rows = session.execute(
                statement,
                {"embedding": sqlite_vec.serialize_float32(embedding)},
            ).all()
        requested_tags = set(tags or [])
        matches = [
            (memory, (1.0 + (1.0 - distance)) / 2.0)
            for memory, distance in rows
            if requested_tags.issubset(memory.tags)
        ]
        return [
            match for match in sorted(matches, key=lambda item: item[1], reverse=True)
            if match[1] >= settings.memory_min_similarity
        ][:settings.memory_search_limit]

    def update(
        self, agent_id: int, memory_id: int, content: str | None = None,
        embedding: list[float] | None = None, category: str | None | _Unset = _UNSET,
        tags: list[str] | None = None,
    ) -> Memory:
        if content is not None:
            self._validate_content(content)
        if (content is None) != (embedding is None):
            raise ValueError("Content and embedding must be updated together.")
        if embedding is not None:
            self._validate_embedding(embedding)
        with self._session_factory.begin() as session:
            memory = session.scalar(select(Memory).where(Memory.id == memory_id, Memory.agent_id == agent_id))
            if memory is None:
                raise MemoryNotFoundError(memory_id)
            if content is not None:
                memory.content = content
                session.execute(
                    text("UPDATE memory_embeddings SET embedding = :embedding WHERE rowid = :id"),
                    {"id": memory_id, "embedding": sqlite_vec.serialize_float32(embedding)},
                )
            if category is not _UNSET:
                memory.category = category
            if tags is not None:
                memory.tags = tags
            memory.updated_at = datetime.now(UTC).replace(tzinfo=None)
        return memory

    def get(self, agent_id: int, memory_id: int) -> Memory:
        with self._session_factory() as session:
            memory = session.scalar(
                select(Memory).where(Memory.id == memory_id, Memory.agent_id == agent_id)
            )
            if memory is None:
                raise MemoryNotFoundError(memory_id)
            return memory

    def delete(self, agent_id: int, memory_id: int) -> None:
        with self._session_factory.begin() as session:
            memory = session.scalar(select(Memory).where(Memory.id == memory_id, Memory.agent_id == agent_id))
            if memory is None:
                raise MemoryNotFoundError(memory_id)
            session.execute(text("DELETE FROM memory_embeddings WHERE rowid = :id"), {"id": memory_id})
            session.delete(memory)

    @staticmethod
    def _validate_content(content: str) -> None:
        if not content.strip():
            raise ValueError("Memory content must not be empty.")

    @staticmethod
    def _validate_embedding(embedding: list[float]) -> None:
        if len(embedding) != settings.embedding_dimension:
            raise ValueError("Embedding has an invalid dimension.")
