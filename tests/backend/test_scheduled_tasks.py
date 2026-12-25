"""Execution-engine tests for scheduled tasks."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository
from avalon.backend.services.scheduled_tasks import ScheduledTaskScheduler


@pytest.fixture
def repositories(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.add(Agent(key="agent", name="Agent"))
    try:
        yield ScheduledTaskRepository(factory), ChatRepository(factory), factory
    finally:
        engine.dispose()


def create_task(repository, factory, *, now=datetime(2026, 10, 1, 8, tzinfo=timezone.utc), **changes):
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    return repository.create_task(now=now, **{
        "name": "Report", "task_type": "prompt", "agent_id": agent_id, "prompt": "Report",
        "schedule_type": "daily", "schedule_time": "09:00", **changes,
    })


def test_summary_task_is_created_once_without_resetting_schedule(repositories):
    repository, _, factory = repositories
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    task = repository.ensure_summary_task(agent_id)
    assert (task.task_type, task.schedule_type, task.schedule_time) == ("system", "daily", "04:00")
    repository.update_task(task.id, schedule_time="05:00")
    assert repository.ensure_summary_task(agent_id).schedule_time == "05:00"
    assert len([item for item in repository.list_tasks() if item.task_type == "system"]) == 1


@pytest.mark.asyncio
async def test_system_task_failure_is_recorded_without_creating_a_chat(repositories):
    repository, chats, factory = repositories
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    task = repository.ensure_summary_task(agent_id)

    async def execute(task, chat_id):
        assert chat_id is None
        raise RuntimeError("failed")

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    scheduler.start()
    assert await scheduler.enqueue_task(task.id)
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()
    loaded = repository.get_task(task.id)
    assert loaded.last_execution_status == "failed"
    assert loaded.chat_id is None
    assert chats.list_chats() == []


@pytest.mark.asyncio
async def test_manual_tasks_share_fifo_queue_and_keep_schedule(repositories):
    repository, chats, factory = repositories
    first = create_task(repository, factory, name="First", enabled=False)
    second = create_task(repository, factory, name="Second", enabled=False)
    started = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def execute(task, chat_id):
        calls.append((task.id, chat_id))
        if task.id == first.id:
            started.set()
            await release.wait()

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    before = repository.get_task(first.id).next_execution_at
    scheduler.start()
    assert await scheduler.enqueue_task(first.id)
    assert not await scheduler.enqueue_task(first.id)
    assert await scheduler.enqueue_task(second.id)
    await started.wait()
    assert scheduler.runtime_status(first.id) == "Running"
    assert scheduler.runtime_status(second.id) == "Queued"
    release.set()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    assert [task_id for task_id, _ in calls] == [first.id, second.id]
    assert repository.get_task(first.id).next_execution_at == before
    assert repository.get_task(first.id).last_execution_status == "completed"
    assert chats.get_chat(repository.get_task(first.id).chat_id).title == "First"


@pytest.mark.asyncio
async def test_recovery_deduplicates_interrupted_and_overdue_tasks(repositories):
    repository, chats, factory = repositories
    task = create_task(repository, factory)
    now = datetime(2026, 10, 2, 10, tzinfo=timezone.utc)
    repository.update_execution_fields(task.id, execution_started_at=now - timedelta(hours=1))
    calls = []

    async def execute(task, chat_id):
        calls.append(task.id)

    scheduler = ScheduledTaskScheduler(repository, chats, execute, now=lambda: now)
    scheduler.start()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    loaded = repository.get_task(task.id)
    assert calls == [task.id]
    assert loaded.execution_started_at is None
    assert loaded.next_execution_at > now.replace(tzinfo=None)


@pytest.mark.asyncio
async def test_weekly_tasks_recover_and_continue_scheduling(repositories):
    repository, chats, factory = repositories
    current = [datetime(2026, 10, 5, 10, tzinfo=timezone.utc)]
    recovered = create_task(
        repository, factory, name="Recovered", schedule_type="weekly", schedule_time="09:00", weekdays=[1],
    )
    interrupted = create_task(
        repository, factory, name="Interrupted", schedule_type="weekly", schedule_time="09:00", weekdays=[1],
    )
    repository.update_execution_fields(interrupted.id, execution_started_at=current[0] - timedelta(hours=1))
    weekly_due_later = create_task(
        repository, factory, name="Later weekly", schedule_type="weekly", schedule_time="09:00", weekdays=[1],
        now=current[0],
    )
    following = create_task(repository, factory, name="Following", now=current[0])
    repository.update_execution_fields(weekly_due_later.id, next_execution_at=current[0] + timedelta(hours=1))
    repository.update_execution_fields(following.id, next_execution_at=current[0] + timedelta(hours=2))
    calls = []
    recovered_done = asyncio.Event()
    weekly_done = asyncio.Event()
    following_done = asyncio.Event()

    async def execute(task, chat_id):
        calls.append(task.id)
        if task.id == interrupted.id:
            recovered_done.set()
        elif task.id == weekly_due_later.id:
            weekly_done.set()
        elif task.id == following.id:
            following_done.set()

    scheduler = ScheduledTaskScheduler(repository, chats, execute, now=lambda: current[0], poll_interval=0.01)
    scheduler.start()
    await asyncio.wait_for(recovered_done.wait(), timeout=1)

    current[0] += timedelta(hours=1)
    await asyncio.wait_for(weekly_done.wait(), timeout=1)
    current[0] += timedelta(hours=1)
    await asyncio.wait_for(following_done.wait(), timeout=1)
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    assert calls.count(recovered.id) == 1
    assert calls.count(interrupted.id) == 1
    assert calls.count(weekly_due_later.id) == 1
    assert calls.count(following.id) == 1
    assert repository.get_task(recovered.id).next_execution_at > current[0].replace(tzinfo=None)
    assert repository.get_task(interrupted.id).next_execution_at > current[0].replace(tzinfo=None)
    assert repository.get_task(weekly_due_later.id).next_execution_at > current[0].replace(tzinfo=None)


@pytest.mark.asyncio
async def test_due_task_advances_schedule_but_disabled_task_is_not_queued(repositories):
    repository, chats, factory = repositories
    due = create_task(repository, factory)
    disabled = create_task(repository, factory, enabled=False)
    now = datetime(2026, 10, 2, 10, tzinfo=timezone.utc)
    calls = []

    async def execute(task, chat_id):
        calls.append(task.id)

    scheduler = ScheduledTaskScheduler(repository, chats, execute, now=lambda: now)
    scheduler.start()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    assert calls == [due.id]
    assert repository.get_task(due.id).next_execution_at > now.replace(tzinfo=None)
    assert repository.get_task(disabled.id).last_execution_at is None


@pytest.mark.asyncio
async def test_executor_failure_is_visible_and_does_not_block_next_task(repositories):
    repository, chats, factory = repositories
    failed = create_task(repository, factory, name="Failed", enabled=False)
    succeeding = create_task(repository, factory, name="Succeeding", enabled=False)
    calls = []

    async def execute(task, chat_id):
        calls.append(task.id)
        if task.id == failed.id:
            raise RuntimeError("broken")

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    scheduler.start()
    assert await scheduler.enqueue_task(failed.id)
    assert await scheduler.enqueue_task(succeeding.id)
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    failed_task = repository.get_task(failed.id)
    assert calls == [failed.id, succeeding.id]
    assert failed_task.last_execution_status == "failed"
    messages = chats.get_messages(failed_task.chat_id)
    assert messages[-1].content == "Task-Ausführung fehlgeschlagen: broken"
    assert messages[-1].source_task_id == failed.id
    assert messages[-1].source_task_name == "Failed"


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,stored", [(False, False), ("auto", None)])
async def test_new_task_chat_uses_default_model_settings(repositories, mode, stored):
    repository, chats, factory = repositories
    task = create_task(repository, factory, enabled=False)

    async def execute(task, chat_id):
        pass

    scheduler = ScheduledTaskScheduler(
        repository, chats, execute, default_model_provider=lambda: ("default", mode),
    )
    scheduler.start()
    assert await scheduler.enqueue_task(task.id)
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    chat = chats.get_chat(repository.get_task(task.id).chat_id)
    assert (chat.agent_id, chat.model_key, chat.think_mode) == (task.agent_id, "default", stored)


@pytest.mark.asyncio
async def test_existing_task_chat_is_reused(repositories):
    repository, chats, factory = repositories
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    existing = chats.create_chat("Existing", agent_id=agent_id)
    task = create_task(repository, factory, chat_id=existing.id, enabled=False)
    used_chat_ids = []

    async def execute(task, chat_id):
        used_chat_ids.append(chat_id)

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    scheduler.start()
    assert await scheduler.enqueue_task(task.id)
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()

    assert used_chat_ids == [existing.id]
    assert repository.get_task(task.id).chat_id == existing.id

@pytest.mark.asyncio
async def test_concurrent_manual_starts_accept_exactly_one_task(repositories):
    repository, chats, factory = repositories
    task = create_task(repository, factory, enabled=False)
    started = asyncio.Event()
    release = asyncio.Event()

    async def execute(current, chat_id):
        started.set()
        await release.wait()

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    scheduler.start()
    results = await asyncio.gather(
        scheduler.enqueue_task(task.id), scheduler.enqueue_task(task.id),
    )
    assert results.count(True) == 1
    await started.wait()
    release.set()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    await scheduler.stop()
