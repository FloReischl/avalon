"""Sequential execution engine for persistent scheduled tasks."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.models import ScheduledTask
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository, next_execution_at


logger = logging.getLogger(__name__)
TaskExecutor = Callable[[ScheduledTask, int | None], Awaitable[None]]


class ScheduledTaskScheduler:
    """Poll due tasks and execute their IDs in one in-memory FIFO queue."""

    def __init__(
        self,
        repository: ScheduledTaskRepository,
        chat_repository: ChatRepository,
        executor: TaskExecutor,
        *,
        now: Callable[[], datetime] | None = None,
        poll_interval: float = 1.0,
        default_model_provider: Callable[[], tuple[str, bool | None]] | None = None,
    ) -> None:
        self._repository = repository
        self._chat_repository = chat_repository
        self._executor = executor
        self._default_model_provider = default_model_provider
        self._now = now or (lambda: datetime.now().astimezone())
        self._poll_interval = poll_interval
        self._queue: asyncio.Queue[int] = asyncio.Queue()
        self._states: dict[int, str] = {}
        self._state_lock = asyncio.Lock()
        self._poller: asyncio.Task[None] | None = None
        self._worker: asyncio.Task[None] | None = None

    def start(self) -> None:
        """Recover once, then begin polling and processing in the background."""
        if self._worker is not None:
            return
        self._recover_overdue_tasks()
        self._worker = asyncio.create_task(self._run_queue())
        self._poller = asyncio.create_task(self._poll_due_tasks())

    async def stop(self) -> None:
        """Stop background work; a cancelled running task remains recoverable."""
        tasks = [task for task in (self._poller, self._worker) if task is not None]
        self._poller = self._worker = None
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def enqueue_task(self, task_id: int) -> bool:
        """Queue a manual execution unless that task is already active."""
        async with self._state_lock:
            if task_id in self._states or self._repository.get_task(task_id) is None:
                return False
            self._enqueue(task_id)
            return True

    def runtime_status(self, task_id: int) -> str | None:
        """Return the non-persistent Queued/Running state for one task."""
        return self._states.get(task_id)

    async def delete_task(self, task_id: int) -> bool | None:
        """Delete a waiting task, but never one which is already running."""
        async with self._state_lock:
            if self._states.get(task_id) == "Running":
                return None
            return self._repository.delete_task(task_id)

    def _enqueue(self, task_id: int) -> None:
        self._states[task_id] = "Queued"
        self._queue.put_nowait(task_id)

    def _recover_overdue_tasks(self) -> None:
        now = self._now()
        candidates = {
            task.id: task for task in self._repository.get_due_tasks(now)
        }
        for task in self._repository.get_interrupted_tasks():
            candidates[task.id] = task
        for task in candidates.values():
            self._advance_schedule(task, now)
            self._enqueue(task.id)

    async def _poll_due_tasks(self) -> None:
        while True:
            self._enqueue_due_tasks()
            await asyncio.sleep(self._poll_interval)

    def _enqueue_due_tasks(self) -> None:
        now = self._now()
        for task in self._repository.get_due_tasks(now):
            if task.id in self._states:
                continue
            self._advance_schedule(task, now)
            self._enqueue(task.id)

    def _advance_schedule(self, task: ScheduledTask, now: datetime) -> None:
        self._repository.update_execution_fields(
            task.id,
            next_execution_at=next_execution_at(
                schedule_type=task.schedule_type,
                schedule_time=task.schedule_time,
                weekdays=json.loads(task.weekdays) if task.weekdays is not None else None,
                month_day=task.month_day,
                reference=now,
            ),
        )

    async def _run_queue(self) -> None:
        while True:
            task_id = await self._queue.get()
            try:
                await self._execute_task(task_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Unexpected scheduled-task engine failure for task %s", task_id)
            finally:
                self._states.pop(task_id, None)
                self._queue.task_done()

    async def _execute_task(self, task_id: int) -> None:
        task = self._repository.get_task(task_id)
        if task is None:
            return
        self._states[task_id] = "Running"
        chat_id = None if task.task_type == "system" else self._resolve_chat(task)
        started = self._now()
        self._repository.update_execution_fields(task.id, execution_started_at=started)
        try:
            await self._executor(task, chat_id)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.exception("Scheduled task %s failed", task.id)
            if chat_id is not None:
                self._chat_repository.add_message(
                    chat_id, "assistant", f"Task-Ausführung fehlgeschlagen: {error}", agent_id=task.agent_id,
                    source_task_id=task.id, source_task_name=task.name,
                )
                self._chat_repository.mark_task_error_unread(chat_id)
            self._repository.update_execution_fields(
                task.id, last_execution_at=self._now(), last_execution_status="failed",
                execution_started_at=None,
            )
        else:
            self._repository.update_execution_fields(
                task.id, last_execution_at=self._now(), last_execution_status="completed",
                execution_started_at=None,
            )

    def _resolve_chat(self, task: ScheduledTask) -> int:
        if task.chat_id is not None and self._chat_repository.get_chat(task.chat_id) is not None:
            return task.chat_id
        model_key, think_mode = self._default_model_provider() if self._default_model_provider else (None, None)
        if think_mode == "auto":
            think_mode = None
        chat = self._chat_repository.create_chat(
            task.name, agent_id=task.agent_id, model_key=model_key, think_mode=think_mode,
        )
        self._repository.update_task(task.id, chat_id=chat.id)
        return chat.id
