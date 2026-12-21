"""Concrete prompt and workflow execution for scheduled tasks."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.authorization.guard import PermissionGuard
from avalon.backend.authorization.permissions import build_permission_registry
from avalon.backend.authorization.requests import AuthorizationRequestManager
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.persistence.models import ScheduledTask
from avalon.backend.persistence.workflow_execution_repository import TERMINAL_STATES, WorkflowExecutionRepository
from avalon.backend.services.chat import ChatService
from avalon.backend.services.workflows import WorkflowExecutionError, WorkflowService
from avalon.backend.workflow_confirmations import get_workflow_confirmation_manager
from avalon.backend.user_config import initialize_user_config
from avalon.backend.services.inference_queue import current_inference_turn


class ScheduledTaskExecutor:
    """Execute one task through the normal chat or workflow mechanisms."""

    def __init__(
        self,
        chat_service: ChatService,
        workflow_service: WorkflowService,
        session_factory: sessionmaker[Session],
        *,
        think_mode: bool | None = None,
    ) -> None:
        self._chat_service = chat_service
        self._workflow_service = workflow_service
        self._session_factory = session_factory
        self._think_mode = think_mode

    async def __call__(self, task: ScheduledTask, chat_id: int) -> None:
        self._preflight_permissions(task.agent_id)
        if task.task_type == "prompt":
            assert task.prompt is not None
            await self._chat_service.execute_task(
                chat_id, task.prompt, use_context=task.use_context,
                source_task_id=task.id, source_task_name=task.name,
                think_mode=self._think_mode,
            )
            return
        if task.task_type != "workflow" or task.workflow_key is None:
            raise RuntimeError("Invalid scheduled task type.")

        await self._authorize_workflow(task)
        payload = json.loads(task.workflow_payload or "null")
        turn = current_inference_turn.get()
        invocation_id = turn.invocation_id if turn is not None else str(uuid.uuid4())
        execution = await self._workflow_service.execute(
            task.workflow_key, payload, chat_id, invocation_id,
            initialize_user_config().hosting.base_url, task.agent_id,
            use_context=task.use_context, source_task_id=task.id,
            source_task_name=task.name, non_interactive=True,
        )
        repository = WorkflowExecutionRepository(self._session_factory)
        while True:
            workflow_execution = repository.get(execution.workflow_execution_id)
            if workflow_execution is None:
                raise WorkflowExecutionError("Workflow execution does not exist.")
            if workflow_execution.state == "completed":
                return
            if workflow_execution.state in TERMINAL_STATES:
                raise WorkflowExecutionError(f"Workflow execution {workflow_execution.state}.")
            confirmation = get_workflow_confirmation_manager().pending()
            if confirmation is not None and confirmation.execution_id == execution.workflow_execution_id:
                raise WorkflowExecutionError("Workflow requires user confirmation.")
            await asyncio.sleep(0.05)

    def _preflight_permissions(self, agent_id: int) -> None:
        """Require a current grant for every configured task-agent permission."""
        repository = AuthorizationRepository(self._session_factory)
        now = datetime.now()
        for permission_set, catalog in repository.get_active_permission_sets(agent_id):
            if repository.get_active_grant(permission_set.id, now) is None:
                raise PermissionDenied(
                    f"{catalog.context}/{catalog.key} has no valid grant for scheduled task execution."
                )

    async def _authorize_workflow(self, task: ScheduledTask) -> None:
        repository = AuthorizationRepository(self._session_factory)
        guard = PermissionGuard(
            repository, build_permission_registry(), AuthorizationRequestManager()
        )

        async def allowed(_: list[object]) -> None:
            return None

        await guard.execute(
            task.agent_id, "workflow", "execute", [task.workflow_key], allowed,
            "Scheduled task", interactive=False,
        )
