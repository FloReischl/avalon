from avalon.shared.api_schemas import (
    WorkflowAgentMessageRequest,
    WorkflowConfirmationRequest,
    WorkflowConfirmationResponse,
    WorkflowConfirmationSubmitRequest,
    WorkflowRuntimeUpdateRequest,
    WorkflowRuntimeUpdateResponse,
)

from ._base import ApiClientBase


class WorkflowExecutionsClient(ApiClientBase):
    async def get_pending_confirmations(
        self, *, timeout: float | None = None
    ) -> WorkflowConfirmationResponse | None:
        payload = await self._json(
            method="get", path="workflow-executions/confirmations/pending", timeout=timeout
        )
        return None if payload is None else WorkflowConfirmationResponse.model_validate(payload)

    async def cancel_confirmation(
        self, *, confirmation_id: str, timeout: float | None = None
    ) -> None:
        await self._empty(
            method="post", path=f"workflow-executions/confirmations/{confirmation_id}/cancel",
            timeout=timeout,
        )

    async def confirm_confirmation(
        self, *, confirmation_id: str, request: WorkflowConfirmationSubmitRequest,
        timeout: float | None = None,
    ) -> None:
        await self._empty(
            method="post", path=f"workflow-executions/confirmations/{confirmation_id}/confirm",
            body=request, timeout=timeout,
        )

    async def request_confirmation(
        self, *, execution_id: int, request: WorkflowConfirmationRequest,
        timeout: float | None = None,
    ) -> list[dict[str, object]]:
        return await self._json(
            method="post", path=f"workflow-executions/{execution_id}/confirmation",
            body=request, timeout=timeout,
        )

    async def update_runtime(
        self, *, execution_id: int, request: WorkflowRuntimeUpdateRequest,
        timeout: float | None = None,
    ) -> WorkflowRuntimeUpdateResponse:
        return await self._model(
            WorkflowRuntimeUpdateResponse, method="patch",
            path=f"workflow-executions/{execution_id}/runtime", body=request, timeout=timeout,
        )

    async def create_agent_message(
        self, *, execution_id: int, request: WorkflowAgentMessageRequest,
        timeout: float | None = None,
    ) -> None:
        await self._empty(
            method="post", path=f"workflow-executions/{execution_id}/agent-message",
            body=request, timeout=timeout,
        )
