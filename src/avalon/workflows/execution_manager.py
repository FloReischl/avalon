"""Local persistence setup for debugging registered workflows."""

import asyncio
from datetime import datetime
from io import StringIO
import json
from pathlib import Path

from sqlalchemy import select
import sys
from typing import Any, Callable, Coroutine
from avalon.client import AvalonClient
from avalon.shared.api_schemas import WorkflowRuntimeUpdateRequest

from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.models import Agent, Chat, TechnicalMessage, WorkflowExecution
from avalon.backend.workflows_config import load_workflows_config

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS_CONFIG_PATH = PROJECT_ROOT / "deploy/blueprints/user.flo/workflows.yaml"


class WorkflowExecutionManager:
    """Run local workflow debugging, closing the supplied client after execution."""

    def __init__(self, client: AvalonClient) -> None:
        self.client = client

    def _create_execution(
        self,
        chat_title: str,
        workflow_key: str,
    ) -> int:
        workflows = load_workflows_config(WORKFLOWS_CONFIG_PATH)
        try:
            workflows.get(workflow_key)
        except KeyError as exc:
            raise KeyError(f"Unknown workflow: {workflow_key}") from exc

        engine = create_database_engine()
        factory = create_session_factory(engine)
        try:
            with factory.begin() as session:
                agent = session.scalar(
                    select(Agent).where(Agent.key == self.client.agent_key)
                )
                if agent is None:
                    raise LookupError(f"Agent '{self.client.agent_key}' does not exist.")

                chat = session.scalar(
                    select(Chat)
                    .where(Chat.title == chat_title)
                    .order_by(Chat.created_at.desc(), Chat.id.desc())
                )
                if chat is None:
                    raise LookupError(f"Chat '{chat_title}' not found.")
                if chat.agent_id != agent.id:
                    raise ValueError("Chat does not belong to agent.")

                progress_message = TechnicalMessage(
                    chat_id=chat.id,
                    seq=chat.next_message_seq,
                    agent_id=chat.agent_id,
                )
                chat.next_message_seq += 1
                execution = WorkflowExecution(
                    progress_message=progress_message,
                    workflow_key=workflow_key,
                    state="running",
                )
                session.add_all([progress_message, execution])
                session.flush()
                return execution.id
        finally:
            engine.dispose()


    def run_workflow(
        self,
        callback: Callable[[], Coroutine[Any, Any, None]],
        chat_title: str,
        workflow_key: str,
        payload: list | dict | None = None,
        **kwargs: Any,
    ) -> int:
        async def run() -> int:
            original_stdin = sys.stdin
            try:
                execution_id = self._create_execution(chat_title, workflow_key)
                try:
                    await self.prepare_client(execution_id, payload, **kwargs)
                    print("🚀 Starte Workflow-Skript")
                    print(f"📡 Backend: {self.client.http.base_url}")
                    print("=" * 60)
                    await callback()
                except Exception as error:
                    try:
                        await self.client.api.workflow_executions.update_runtime(
                            execution_id=execution_id,
                            request=WorkflowRuntimeUpdateRequest(state="failed"),
                        )
                    except Exception as status_error:
                        error.add_note(f"Could not mark workflow execution {execution_id} as failed: {status_error}")
                    raise
                await self.client.api.workflow_executions.update_runtime(
                    execution_id=execution_id,
                    request=WorkflowRuntimeUpdateRequest(state="completed"),
                )
                print("✅ Workflow erfolgreich beendet (Exit Code 0).")
                return execution_id
            finally:
                sys.stdin = original_stdin
                await self.client.close()

        return asyncio.run(run())

    async def prepare_client(self, execution_id: int, payload: list | dict | None = None, **kwargs):
        envelope = {
            "avalon": {
                "backend_url": self.client.http.base_url,
                "agent_key": self.client.agent_key,
                "workflow_execution_id": execution_id,
                "model_context": kwargs.get("model_context"),
                "current_datetime": kwargs.get("current_datetime", datetime.now().isoformat()),
            },
            "payload": payload or [],
        }
        sys.stdin = StringIO(json.dumps(envelope))
