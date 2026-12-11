"""Behavioral checks for incremental chat embedding indexing."""

import pytest
from sqlalchemy import text

from avalon.backend.persistence.chat_embedding_repository import ChatEmbeddingRepository
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.scheduled_task_repository import EMBEDDING_TASK_NAME, ScheduledTaskRepository
from avalon.backend.services.chat_embeddings import index_chat_embeddings


@pytest.fixture
def repositories(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    return ChatRepository(factory), ChatEmbeddingRepository(factory), factory


class Embeddings:
    num_ctx = 4

    def __init__(self):
        self.inputs = []

    async def embed(self, content, *, task):
        assert task == "document"
        self.inputs.append(content)
        return [1.0] * 768


@pytest.mark.asyncio
async def test_incremental_index_and_deletion(repositories):
    chats, index, factory = repositories
    chat = chats.create_chat_with_message("Title", "user", "First question")
    chats.add_message(chat.id, "assistant", "Answer")
    model = Embeddings()

    await index_chat_embeddings(index, model)
    assert len(model.inputs) == 2
    assert model.inputs[1] == "First qu..."
    assert index.pending() == []
    await index_chat_embeddings(index, model)
    assert len(model.inputs) == 2
    with factory.begin() as session:
        session.execute(text("UPDATE chats SET title = 'Changed' WHERE id = :id"), {"id": chat.id})
    assert len(index.pending()) == 1
    await index_chat_embeddings(index, model)
    assert len(model.inputs) == 3
    chats.delete_chat(chat.id)
    with factory() as session:
        assert session.scalar(text("SELECT count(*) FROM chat_embedding_documents")) == 0
        assert session.scalar(text("SELECT count(*) FROM chat_embeddings")) == 0


@pytest.mark.asyncio
async def test_changed_during_embedding_remains_pending(repositories):
    chats, index, factory = repositories
    chat = chats.create_chat("old")

    class Changing(Embeddings):
        async def embed(self, content, *, task):
            with factory.begin() as session:
                session.execute(text("UPDATE chats SET title = 'new' WHERE id = :id"), {"id": chat.id})
            return await super().embed(content, task=task)

    await index_chat_embeddings(index, Changing())
    assert len(index.pending()) == 1


@pytest.mark.asyncio
async def test_five_errors_stop_and_fail_task(repositories, caplog):
    chats, index, _ = repositories
    for i in range(6):
        chats.create_chat(f"chat {i}")

    class Failing(Embeddings):
        async def embed(self, content, *, task):
            self.inputs.append(content)
            raise ValueError("underlying error")

    model = Failing()
    with pytest.raises(RuntimeError, match="5 document"):
        await index_chat_embeddings(index, model)
    assert len(model.inputs) == 5
    assert "underlying error" in caplog.text
    assert len(index.pending()) == 6


def test_system_task_is_created_once(repositories):
    _, _, factory = repositories
    repository = ScheduledTaskRepository(factory)
    task = repository.ensure_embedding_task(1)
    assert repository.ensure_embedding_task(1).id == task.id
    assert (task.name, task.task_type, task.schedule_type, task.schedule_time) == (
        EMBEDDING_TASK_NAME, "system", "daily", "04:00"
    )
