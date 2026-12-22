"""Out-of-process execution of registered workflows."""

from __future__ import annotations

import asyncio
import json
import logging
import sys

from pydantic import JsonValue

from avalon.backend.workflows_config import WorkflowsConfig, get_workflows_config
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.workflow_execution_repository import WorkflowExecutionRepository
from avalon.backend.services.context_compression import (
    build_current_datetime_context,
    build_model_context,
    parse_compressed_context,
)
from avalon.backend.services.workflow_events import WorkflowExecutionEvent, get_workflow_event_manager
from avalon.backend.services.chat_operations import ChatOperation, chat_operations
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.shared.service_models import WorkflowExecutionResponse
from avalon.backend.state import get_avalon_state


logger = logging.getLogger(__name__)


class WorkflowExecutionError(RuntimeError):
    """A registered workflow ended unsuccessfully."""


class WorkflowService:
    """Resolve server-owned workflow keys and execute them safely."""

    def __init__(
        self,
        config: WorkflowsConfig | None = None,
        repository: WorkflowExecutionRepository | None = None,
        chat_repository: ChatRepository | None = None,
    ) -> None:
        self._config = config
        self._repository = repository
        self._chat_repository = chat_repository

    def _repositories_for_call(
        self,
    ) -> tuple[WorkflowExecutionRepository, ChatRepository, object | None]:
        if self._repository is not None and self._chat_repository is not None:
            return self._repository, self._chat_repository, None
        if self._repository is not None or self._chat_repository is not None:
            raise RuntimeError(
                "WorkflowService requires both repositories when dependencies are injected."
            )
        engine = create_database_engine()
        factory = create_session_factory(engine)
        return WorkflowExecutionRepository(factory), ChatRepository(factory), engine

    def _context_identity(self, chat_repository: ChatRepository, agent_id: int | None):
        state = get_avalon_state()

        if agent_id is None:
            raise WorkflowExecutionError("Workflow chat has no assigned agent.")

        persisted_agent = chat_repository.get_agent_by_id(agent_id)
        if persisted_agent is None:
            raise WorkflowExecutionError(f"Agent {agent_id} does not exist.")

        configured_agent = state.get_agent(persisted_agent.key)
        if configured_agent is None:
            raise WorkflowExecutionError(
                f"Agent '{persisted_agent.key}' is not configured."
            )
        return configured_agent

    async def execute(self, workflow_key: str, payload: JsonValue, chat_id: int, invocation_id: str, backend_url: str, agent_id: int, *, use_context: bool = True, source_task_id: int | None = None, source_task_name: str | None = None, non_interactive: bool = False) -> WorkflowExecutionResponse:
        if not isinstance(agent_id, int) or isinstance(agent_id, bool) or agent_id < 1:
            raise WorkflowExecutionError("Workflow execution requires a parent agent.")
        config = self._config or get_workflows_config()
        try:
            workflow = config.get(workflow_key)
        except KeyError as exc:
            raise WorkflowExecutionError(f"Unknown workflow: {workflow_key}") from exc

        operation = chat_operations.try_acquire_operation(chat_id)
        if operation is None:
            raise WorkflowExecutionError("Chat has an active operation.")
        repository, chat_repository, engine = self._repositories_for_call()
        if not repository.chat_matches_agent(chat_id, agent_id):
            operation.release()
            if engine is not None:
                engine.dispose()
            raise WorkflowExecutionError("Workflow execution context does not belong to agent.")

        chat = chat_repository.get_chat(chat_id)
        if chat is None:
            operation.release()
            if engine is not None:
                engine.dispose()
            raise WorkflowExecutionError(f"Chat {chat_id} does not exist.")

        identity = self._context_identity(chat_repository, chat.agent_id)
        context_messages = chat_repository.get_llm_context_messages(chat_id) if use_context else []
        model_context = build_model_context(
            context_messages,
            parse_compressed_context(chat.compressed_context),
            chat.compressed_through_seq if use_context else 0,
            chat_repository.get_tool_result_context(chat_id, context_messages) if use_context else "",
        )

        execution = repository.create(
            chat_id,
            invocation_id,
            workflow_key,
            agent_id=chat.agent_id,
            source_task_id=source_task_id,
            source_task_name=source_task_name,
        )
        self._publish(execution)
        envelope = {
            "avalon": {
                "workflow_execution_id": execution.id,
                "invocation_id": (
                    current_inference_turn.get().invocation_id
                    if current_inference_turn.get() is not None else invocation_id
                ),
                "backend_url": backend_url,
                "agent_key": identity.key,
                "model_context": model_context,
                "current_datetime": build_current_datetime_context(),
                "non_interactive": non_interactive,
            },
            "payload": payload,
        }
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable, str(workflow.file_path), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            assert process.stdin is not None
            process.stdin.write(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            await process.stdin.drain()
            process.stdin.close()
            asyncio.create_task(
                self._monitor(process, execution.id, workflow_key, repository, engine, operation)
            )
            return WorkflowExecutionResponse(workflow_execution_id=execution.id)
        except Exception as exc:
            operation.release()
            updated = repository.append_process_failure(
                execution.id, f"Workflow failed to start: {exc}"
            )
            if updated is not None:
                self._publish(updated)
            if engine is not None:
                engine.dispose()
            raise

    async def wait_for_completion(self, execution_id: int) -> None:
        """Wait for a workflow started through a non-interactive MCP call."""
        repository, _, engine = self._repositories_for_call()
        try:
            while True:
                execution = repository.get(execution_id)
                if execution is None:
                    raise WorkflowExecutionError("Workflow execution does not exist.")
                if execution.state == "completed":
                    return
                if execution.state in {"failed", "aborted"}:
                    raise WorkflowExecutionError(
                        f"Workflow execution {execution.state}."
                    )
                await asyncio.sleep(0.05)
        finally:
            if engine is not None:
                engine.dispose()

    async def _pipe_log(self, stream: asyncio.StreamReader | None, log, workflow_key: str) -> None:
        if stream is None:
            return

        while line := await stream.readline():
            log(
                "[workflow:%s] %s",
                workflow_key,
                line.decode("utf-8", errors="replace").rstrip(),
            )

    async def _monitor(self, process, execution_id: int, workflow_key: str, repository: WorkflowExecutionRepository, engine: object | None, operation: ChatOperation) -> None:
        try:
            await asyncio.gather(
                self._pipe_log(process.stdout, logger.info, workflow_key),
                self._pipe_log(process.stderr, logger.error, workflow_key),
            )

            returncode = await process.wait()

            current = repository.get(execution_id)
            if current is None or current.state != "running":
                return

            if returncode == 0:
                updated = repository.update(
                    execution_id,
                    state="completed",
                    progress_content=None,
                    has_progress=False,
                )
            else:
                detail = f"Workflow failed (exit code {returncode})"
                logger.error("workflow=%s exit_code=%s", workflow_key, returncode)
                updated = repository.append_process_failure(execution_id, detail)

            if updated is not None:
                self._publish(updated)
        finally:
            operation.release()
            if engine is not None:
                engine.dispose()

    @staticmethod
    def _publish(execution) -> None:
        get_workflow_event_manager().publish(
            WorkflowExecutionEvent(
                execution.id,
                execution.state,
                json.loads(execution.progress_message.messages),
            )
        )
