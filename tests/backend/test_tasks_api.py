"""Scheduled-task API concurrency contract tests."""

import asyncio
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from avalon.backend.api.routes import tasks as task_routes
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository
from avalon.backend.services.scheduled_tasks import ScheduledTaskScheduler


@pytest_asyncio.fixture
async def task_api(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.add(Agent(key="agent", name="Agent"))
    repository = ScheduledTaskRepository(factory)
    chats = ChatRepository(factory)
    started = asyncio.Event()
    release = asyncio.Event()
    executed: list[int] = []

    async def execute(task, chat_id):
        executed.append(task.id)
        started.set()
        await release.wait()

    scheduler = ScheduledTaskScheduler(repository, chats, execute)
    application = FastAPI()
    application.include_router(task_routes.router, prefix="/api/v1")
    application.state.scheduled_task_scheduler = scheduler
    application.dependency_overrides[task_routes.get_repository] = lambda: repository
    scheduler.start()
    try:
        yield application, repository, factory, scheduler, started, release, executed
    finally:
        release.set()
        await scheduler.stop()
        engine.dispose()


def payload(agent_id: int) -> dict[str, object]:
    return {
        "name": "Report", "task_type": "prompt", "agent_id": agent_id,
        "prompt": "Report", "workflow_key": None, "workflow_payload": None,
        "use_context": False, "schedule_type": "daily", "schedule_time": "09:00",
        "weekdays": None, "month_day": None, "enabled": False, "chat_id": None,
    }


@pytest.mark.asyncio
async def test_concurrent_execute_accepts_one_request_and_running_task_cannot_be_deleted(task_api):
    application, repository, factory, scheduler, started, release, executed = task_api
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    task = repository.create_task(now=datetime(2026, 10, 1, tzinfo=timezone.utc), **payload(agent_id))

    async with AsyncClient(transport=ASGITransport(app=application), base_url="http://test") as client:
        first, second = await asyncio.gather(
            client.post(f"/api/v1/tasks/{task.id}/execute"),
            client.post(f"/api/v1/tasks/{task.id}/execute"),
        )
        assert sorted((first.status_code, second.status_code)) == [202, 409]
        await asyncio.wait_for(started.wait(), timeout=1)
        assert (await client.delete(f"/api/v1/tasks/{task.id}")).status_code == 409

    release.set()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    assert executed == [task.id]


@pytest.mark.asyncio
async def test_system_task_is_read_only_but_can_be_executed(task_api):
    application, repository, factory, scheduler, started, release, executed = task_api
    with factory() as session:
        agent_id = session.scalar(select(Agent.id))
    task = repository.ensure_summary_task(agent_id)
    async with AsyncClient(transport=ASGITransport(app=application), base_url="http://test") as client:
        response = await client.get(f"/api/v1/tasks/{task.id}")
        assert response.json()["task_type"] == "system"
        assert (await client.post("/api/v1/tasks", json={**payload(agent_id), "task_type": "system"})).status_code == 422
        assert (await client.put(f"/api/v1/tasks/{task.id}", json=payload(agent_id))).status_code == 403
        assert (await client.delete(f"/api/v1/tasks/{task.id}")).status_code == 403
        assert (await client.post(f"/api/v1/tasks/{task.id}/execute")).status_code == 202
        await asyncio.wait_for(started.wait(), timeout=1)
    release.set()
    await asyncio.wait_for(scheduler._queue.join(), timeout=1)
    assert executed == [task.id]
    assert repository.get_task(task.id).chat_id is None
