from typing import Any

from ._base import McpClientBase
from .models import WorkflowExecutionResponse


class WorkflowClient(McpClientBase):
    async def execute(self, workflow_key: str, payload: Any, *, timeout: float | None = None) -> WorkflowExecutionResponse:
        return await self._model(WorkflowExecutionResponse, "workflow.execute", {"workflow_key": workflow_key, "payload": payload}, timeout=timeout)
