from app.api.schemas import AuthorizationDecisionRequest, PendingAuthorizationRequestResponse

from ._base import ApiClientBase


class AuthorizationClient(ApiClientBase):
    async def get_all(
        self, *, timeout: float | None = None
    ) -> list[PendingAuthorizationRequestResponse]:
        return await self._models(
            PendingAuthorizationRequestResponse, method="get",
            path="authorization-requests", timeout=timeout,
        )

    async def abort(self, *, request_id: str, timeout: float | None = None) -> None:
        await self._empty(
            method="post", path=f"authorization-requests/{request_id}/abort", timeout=timeout
        )

    async def confirm(
        self, *, request_id: str, request: AuthorizationDecisionRequest,
        timeout: float | None = None,
    ) -> None:
        await self._empty(
            method="post", path=f"authorization-requests/{request_id}/confirm",
            body=request, timeout=timeout,
        )
