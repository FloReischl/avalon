"""Persistence and schedule calculations for scheduled tasks."""

from __future__ import annotations

import json
import os
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from avalon.backend.persistence.models import Agent, ScheduledTask

SUMMARY_TASK_NAME = "Chat Summary"
EMBEDDING_TASK_NAME = "Chat Embeddings"


def next_execution_at(
    *,
    schedule_type: str,
    schedule_time: str,
    weekdays: list[int] | None = None,
    month_day: int | None = None,
    reference: datetime,
) -> datetime:
    """Return the first configured local schedule instant strictly after reference."""
    schedule = _validate_schedule(schedule_type, schedule_time, weekdays, month_day)
    local_reference = _as_local(reference)
    hour, minute = map(int, schedule["schedule_time"].split(":"))
    candidate_time = time(hour, minute, tzinfo=local_reference.tzinfo)

    if schedule_type == "daily":
        candidate = datetime.combine(local_reference.date(), candidate_time)
        if not _is_strictly_after(candidate, local_reference):
            candidate += timedelta(days=1)
        return candidate

    if schedule_type == "weekly":
        selected_days = _decode_weekdays(schedule["weekdays"])
        assert selected_days is not None
        for offset in range(8):
            candidate_date = local_reference.date() + timedelta(days=offset)
            candidate = datetime.combine(candidate_date, candidate_time)
            if candidate_date.isoweekday() in selected_days and _is_strictly_after(candidate, local_reference):
                return candidate
        raise AssertionError("A weekly schedule must have a weekday.")

    candidate = datetime.combine(
        local_reference.date().replace(day=schedule["month_day"]), candidate_time
    ) if local_reference.day <= schedule["month_day"] else None
    if candidate is not None and _is_strictly_after(candidate, local_reference):
        return candidate
    year, month = local_reference.year, local_reference.month + 1
    if month == 13:
        year, month = year + 1, 1
    return datetime(year, month, schedule["month_day"], hour, minute, tzinfo=local_reference.tzinfo)


class ScheduledTaskRepository:
    """Store task configuration and execution fields without running tasks."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def ensure_summary_task(self, agent_id: int, *, now: datetime | None = None) -> ScheduledTask:
        return self._ensure_system_task(SUMMARY_TASK_NAME, agent_id, now=now)

    def ensure_embedding_task(self, agent_id: int, *, now: datetime | None = None) -> ScheduledTask:
        return self._ensure_system_task(EMBEDDING_TASK_NAME, agent_id, now=now)

    def _ensure_system_task(self, name: str, agent_id: int, *, now: datetime | None = None) -> ScheduledTask:
        with self._session_factory() as session:
            task = session.scalar(select(ScheduledTask).where(
                ScheduledTask.task_type == "system", ScheduledTask.name == name
            ))
            if task is not None:
                return task
        return self.create_task(
            name=name, task_type="system", agent_id=agent_id,
            schedule_type="daily", schedule_time="04:00", now=now,
        )

    def create_task(self, *, now: datetime | None = None, **configuration: object) -> ScheduledTask:
        values = self._validated_configuration(configuration)
        reference = now or datetime.now().astimezone()
        values["next_execution_at"] = _utc_naive(next_execution_at(reference=reference, **_schedule_values(values)))
        with self._session_factory() as session:
            self._require_agent(session, values["agent_id"])
            task = ScheduledTask(**values)
            session.add(task)
            session.commit()
            session.refresh(task)
            return task

    def get_task(self, task_id: int) -> ScheduledTask | None:
        with self._session_factory() as session:
            return session.get(ScheduledTask, task_id)

    def list_tasks(self) -> list[ScheduledTask]:
        with self._session_factory() as session:
            return list(session.scalars(select(ScheduledTask).order_by(ScheduledTask.id)).all())

    def update_task(self, task_id: int, *, now: datetime | None = None, **changes: object) -> ScheduledTask | None:
        if not changes:
            return self.get_task(task_id)
        with self._session_factory() as session:
            task = session.get(ScheduledTask, task_id)
            if task is None:
                return None
            values = self._validated_configuration({**self._configuration(task), **changes})
            if values["agent_id"] != task.agent_id:
                self._require_agent(session, values["agent_id"])
            schedule_changed = any(
                values[field] != getattr(task, field)
                for field in ("schedule_type", "schedule_time", "weekdays", "month_day")
            )
            reactivated = not task.enabled and values["enabled"]
            if schedule_changed or reactivated:
                values["next_execution_at"] = _utc_naive(next_execution_at(
                    reference=now or datetime.now().astimezone(), **_schedule_values(values)
                ))
            for field, value in values.items():
                setattr(task, field, value)
            session.commit()
            session.refresh(task)
            return task

    def delete_task(self, task_id: int) -> bool:
        with self._session_factory() as session:
            task = session.get(ScheduledTask, task_id)
            if task is None:
                return False
            session.delete(task)
            session.commit()
            return True

    def get_due_tasks(self, now: datetime) -> list[ScheduledTask]:
        """Return each enabled overdue task once, without changing it."""
        with self._session_factory() as session:
            return list(session.scalars(
                select(ScheduledTask)
                .where(ScheduledTask.enabled.is_(True), ScheduledTask.next_execution_at <= _utc_naive(now))
                .order_by(ScheduledTask.next_execution_at, ScheduledTask.id)
            ).all())

    def get_interrupted_tasks(self) -> list[ScheduledTask]:
        """Return enabled tasks whose previous process ended mid-execution."""
        with self._session_factory() as session:
            return list(session.scalars(
                select(ScheduledTask)
                .where(
                    ScheduledTask.enabled.is_(True),
                    ScheduledTask.execution_started_at.is_not(None),
                )
                .order_by(ScheduledTask.id)
            ).all())

    def update_execution_fields(self, task_id: int, **fields: object) -> bool:
        allowed = {"last_execution_at", "last_execution_status", "next_execution_at", "execution_started_at"}
        if not fields or fields.keys() - allowed:
            raise ValueError("Invalid scheduled task execution fields.")
        if fields.get("last_execution_status") not in {None, "completed", "failed", "interrupted"}:
            raise ValueError("Invalid scheduled task execution status.")
        for field in {"last_execution_at", "next_execution_at", "execution_started_at"} & fields.keys():
            if fields[field] is not None:
                fields[field] = _utc_naive(fields[field])
        with self._session_factory() as session:
            result = session.execute(update(ScheduledTask).where(ScheduledTask.id == task_id).values(**fields))
            session.commit()
            return result.rowcount == 1

    @staticmethod
    def _configuration(task: ScheduledTask) -> dict[str, object]:
        return {field: getattr(task, field) for field in (
            "name", "task_type", "agent_id", "prompt", "workflow_key", "workflow_payload",
            "use_context", "schedule_type", "schedule_time", "weekdays", "month_day", "enabled", "chat_id",
        )}

    @staticmethod
    def _require_agent(session: Session, agent_id: object) -> None:
        if not isinstance(agent_id, int) or session.get(Agent, agent_id) is None:
            raise ValueError(f"Agent {agent_id} does not exist.")

    @staticmethod
    def _validated_configuration(configuration: dict[str, object]) -> dict[str, object]:
        required = {"name", "task_type", "agent_id", "schedule_type", "schedule_time"}
        unknown = configuration.keys() - (required | {"prompt", "workflow_key", "workflow_payload", "use_context", "weekdays", "month_day", "enabled", "chat_id"})
        if required - configuration.keys() or unknown:
            raise ValueError("Invalid scheduled task configuration.")
        name = configuration["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 200:
            raise ValueError("Task name must be non-empty and at most 200 characters.")
        task_type = configuration["task_type"]
        if task_type not in {"prompt", "workflow", "system"}:
            raise ValueError("Invalid scheduled task type.")
        payload = configuration.get("workflow_payload")
        if payload is not None:
            if not isinstance(payload, str):
                payload = json.dumps(payload, ensure_ascii=False)
            try:
                json.loads(payload)
            except (TypeError, json.JSONDecodeError) as error:
                raise ValueError("Workflow payload must be valid JSON.") from error
        prompt = configuration.get("prompt")
        workflow_key = configuration.get("workflow_key")
        if task_type == "prompt" and (not isinstance(prompt, str) or not prompt.strip()):
            raise ValueError("Prompt tasks require a non-empty prompt.")
        if task_type == "workflow":
            if not isinstance(workflow_key, str) or not workflow_key.strip():
                raise ValueError("Workflow tasks require a non-empty workflow key.")
            if payload is None:
                raise ValueError("Workflow tasks require a JSON payload.")
        weekdays = _decode_weekdays(configuration.get("weekdays"))
        schedule = _validate_schedule(configuration["schedule_type"], configuration["schedule_time"], weekdays, configuration.get("month_day"))
        return {
            "name": name.strip(), "task_type": task_type, "agent_id": configuration["agent_id"],
            "prompt": prompt.strip() if task_type == "prompt" else None,
            "workflow_key": workflow_key.strip() if task_type == "workflow" else None,
            "workflow_payload": payload if task_type == "workflow" else None,
            "use_context": bool(configuration.get("use_context", False)),
            **schedule,
            "enabled": bool(configuration.get("enabled", True)), "chat_id": configuration.get("chat_id"),
        }


def _decode_weekdays(value: object) -> list[int] | None:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError("Weekdays must be JSON.") from error
    return value if isinstance(value, list) else None


def _validate_schedule(schedule_type: object, schedule_time: object, weekdays: list[int] | None, month_day: object) -> dict[str, object]:
    if schedule_type not in {"daily", "weekly", "monthly"} or not isinstance(schedule_time, str):
        raise ValueError("Invalid schedule.")
    try:
        hour, minute = map(int, schedule_time.split(":"))
    except ValueError as error:
        raise ValueError("Schedule time must use HH:mm.") from error
    if not (0 <= hour <= 23 and 0 <= minute <= 59) or schedule_time != f"{hour:02d}:{minute:02d}":
        raise ValueError("Schedule time must use HH:mm.")
    if schedule_type == "weekly":
        if not weekdays or any(not isinstance(day, int) or isinstance(day, bool) or day not in range(1, 8) for day in weekdays):
            raise ValueError("Weekly schedules require weekdays from 1 to 7.")
        return {"schedule_type": schedule_type, "schedule_time": schedule_time, "weekdays": json.dumps(sorted(set(weekdays))), "month_day": None}
    if schedule_type == "monthly":
        if not isinstance(month_day, int) or isinstance(month_day, bool) or month_day not in range(1, 29):
            raise ValueError("Monthly schedules require a month day from 1 to 28.")
        return {"schedule_type": schedule_type, "schedule_time": schedule_time, "weekdays": None, "month_day": month_day}
    return {"schedule_type": schedule_type, "schedule_time": schedule_time, "weekdays": None, "month_day": None}


def _schedule_values(values: dict[str, object]) -> dict[str, object]:
    return {"schedule_type": values["schedule_type"], "schedule_time": values["schedule_time"], "weekdays": _decode_weekdays(values["weekdays"]), "month_day": values["month_day"]}


def _as_local(value: datetime) -> datetime:
    local_timezone = _local_timezone()
    return value.astimezone(local_timezone) if value.tzinfo is not None else value.replace(tzinfo=local_timezone)


def _is_strictly_after(candidate: datetime, reference: datetime) -> bool:
    """Compare schedule candidates as instants, including DST fold changes."""
    return candidate.astimezone(timezone.utc) > reference.astimezone(timezone.utc)


def _local_timezone():
    """Return the system zone when it is available as an IANA zone."""
    configured = os.environ.get("TZ")
    if configured:
        try:
            return ZoneInfo(configured)
        except ZoneInfoNotFoundError:
            pass
    try:
        zone_path = Path("/etc/localtime").resolve().relative_to("/usr/share/zoneinfo")
        return ZoneInfo(str(zone_path))
    except (OSError, ValueError, ZoneInfoNotFoundError):
        return datetime.now().astimezone().tzinfo


def _utc_naive(value: datetime) -> datetime:
    return _as_local(value).astimezone(timezone.utc).replace(tzinfo=None)
