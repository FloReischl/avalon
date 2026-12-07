"""Tests for scheduled task persistence and schedule calculations."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent, ScheduledTask
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository, next_execution_at


@pytest.fixture
def repository(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.add_all((Agent(key="active", name="Active"), Agent(key="inactive", name="Inactive")))
    try:
        yield ScheduledTaskRepository(factory), factory
    finally:
        engine.dispose()


def agent_id(factory, key="active"):
    with factory() as session:
        return session.scalar(select(Agent.id).where(Agent.key == key))


def prompt_task(factory, **changes):
    return {
        "name": "Daily prompt", "task_type": "prompt", "agent_id": agent_id(factory),
        "prompt": "Write the report", "schedule_type": "daily", "schedule_time": "09:00",
        **changes,
    }


@pytest.fixture
def berlin_timezone(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Berlin")


def test_schedule_calculation_handles_daily_weekly_and_monthly(berlin_timezone):
    utc = timezone.utc
    reference = datetime(2026, 10, 1, 8, 0, tzinfo=utc).astimezone()
    assert next_execution_at(schedule_type="daily", schedule_time="09:00", reference=reference).date() == reference.date() + timedelta(days=1)
    reference = datetime(2026, 10, 1, 6, 0, tzinfo=utc).astimezone()
    assert next_execution_at(schedule_type="daily", schedule_time="09:00", reference=reference).date() == reference.date()
    assert next_execution_at(schedule_type="weekly", schedule_time="09:00", weekdays=[1, 5], reference=datetime(2026, 10, 2, 10, 0, tzinfo=utc)).date().isoformat() == "2026-10-05"
    assert next_execution_at(schedule_type="weekly", schedule_time="09:00", weekdays=[1], reference=datetime(2026, 10, 5, 10, 0, tzinfo=utc)).date().isoformat() == "2026-10-12"
    assert next_execution_at(schedule_type="monthly", schedule_time="09:00", month_day=28, reference=datetime(2026, 1, 29, 10, 0, tzinfo=utc)).date().isoformat() == "2026-02-28"


@pytest.mark.parametrize(("schedule_type", "schedule_kwargs"), (
    ("daily", {}),
    ("weekly", {"weekdays": [7]}),
    ("monthly", {"month_day": 25}),
))
def test_schedule_after_second_dst_occurrence_is_a_future_instant(
    berlin_timezone, schedule_type, schedule_kwargs
):
    reference = datetime(2026, 10, 25, 1, 15, tzinfo=timezone.utc)

    scheduled = next_execution_at(
        schedule_type=schedule_type,
        schedule_time="02:30",
        reference=reference,
        **schedule_kwargs,
    )

    assert scheduled.astimezone(timezone.utc) > reference
    assert scheduled.tzinfo == ZoneInfo("Europe/Berlin")


def test_persists_prompt_and_workflow_tasks(repository):
    repo, factory = repository
    now = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    prompt = repo.create_task(now=now, **prompt_task(factory))
    workflow = repo.create_task(now=now, **prompt_task(factory, name="Workflow", task_type="workflow", prompt=None, workflow_key="mail.organize", workflow_payload={"inbox": "primary"}, schedule_type="weekly", weekdays=[1, 5]))

    assert repo.get_task(prompt.id).prompt == "Write the report"
    loaded_workflow = repo.get_task(workflow.id)
    assert loaded_workflow.workflow_key == "mail.organize"
    assert loaded_workflow.workflow_payload == '{"inbox": "primary"}'
    assert loaded_workflow.weekdays == "[1, 5]"


def test_validation_rejects_invalid_schedules_and_accepts_inactive_agent(repository):
    repo, factory = repository
    with pytest.raises(ValueError):
        repo.create_task(**prompt_task(factory, schedule_time="9:00"))
    with pytest.raises(ValueError):
        repo.create_task(**prompt_task(factory, schedule_type="weekly", weekdays=[]))
    with pytest.raises(ValueError):
        repo.create_task(**prompt_task(factory, schedule_type="monthly", month_day=29))
    task = repo.create_task(**prompt_task(factory, agent_id=agent_id(factory, "inactive")))
    assert task.agent_id == agent_id(factory, "inactive")


def test_schedule_changes_and_reactivation_recompute_only_when_required(repository, berlin_timezone):
    repo, factory = repository
    initial_now = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    task = repo.create_task(now=initial_now, **prompt_task(factory))
    original = task.next_execution_at

    renamed = repo.update_task(task.id, name="Renamed", now=datetime(2026, 10, 5, 8, 0, tzinfo=timezone.utc))
    assert renamed.next_execution_at == original
    changed = repo.update_task(task.id, schedule_time="11:00", now=datetime(2026, 10, 5, 8, 0, tzinfo=timezone.utc))
    assert changed.next_execution_at == datetime(2026, 10, 5, 9, 0)
    disabled = repo.update_task(task.id, enabled=False)
    assert disabled.next_execution_at == changed.next_execution_at
    enabled = repo.update_task(task.id, enabled=True, now=datetime(2026, 10, 6, 8, 0, tzinfo=timezone.utc))
    assert enabled.next_execution_at == datetime(2026, 10, 6, 9, 0)


def test_due_tasks_are_enabled_only_and_do_not_change_schedule(repository, berlin_timezone):
    repo, factory = repository
    now = datetime(2026, 10, 2, 8, 0, tzinfo=timezone.utc)
    due = repo.create_task(now=datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc), **prompt_task(factory))
    repo.create_task(now=datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc), **prompt_task(factory, name="Disabled", enabled=False))
    newly_created = repo.create_task(now=now, **prompt_task(factory, name="New after scheduled time"))

    assert [task.id for task in repo.get_due_tasks(now)] == [due.id]
    assert repo.get_task(due.id).next_execution_at == due.next_execution_at
    assert repo.get_task(newly_created.id).next_execution_at > now.replace(tzinfo=None)


def test_creation_during_second_dst_occurrence_is_not_due(repository, berlin_timezone):
    repo, factory = repository
    reference = datetime(2026, 10, 25, 1, 15, tzinfo=timezone.utc)

    task = repo.create_task(
        now=reference,
        **prompt_task(factory, schedule_time="02:30"),
    )

    assert task.next_execution_at > reference.replace(tzinfo=None)
    assert repo.get_due_tasks(reference) == []


def test_delete_task_keeps_chat_and_chat_delete_nulls_task(repository):
    repo, factory = repository
    chat = ChatRepository(factory).create_chat("Task chat", agent_id=agent_id(factory))
    task = repo.create_task(**prompt_task(factory, chat_id=chat.id))
    assert repo.delete_task(task.id)
    assert ChatRepository(factory).get_chat(chat.id) is not None

    task = repo.create_task(**prompt_task(factory, chat_id=chat.id))
    assert ChatRepository(factory).delete_chat(chat.id)
    assert repo.get_task(task.id).chat_id is None


def test_execution_fields_are_available_for_ap2(repository):
    repo, factory = repository
    task = repo.create_task(**prompt_task(factory))
    started = datetime(2026, 10, 1, 10, 0, tzinfo=timezone.utc)
    assert repo.update_execution_fields(task.id, execution_started_at=started, last_execution_at=started, last_execution_status="interrupted")
    loaded = repo.get_task(task.id)
    assert loaded.execution_started_at == datetime(2026, 10, 1, 10, 0)
    assert loaded.last_execution_status == "interrupted"
