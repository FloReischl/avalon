from avalon.shared.api_schemas import LlmStatusResponse, LlmTextRequest, LlmTextResponse, SetLlmRequest

from ._base import ApiClientBase


class LlmClient(ApiClientBase):
    async def get(self, *, timeout: float | None = None) -> LlmStatusResponse:
        return await self._model(LlmStatusResponse, method="get", path="llm", timeout=timeout)

    async def set(
        self, request: SetLlmRequest, *, timeout: float | None = None
    ) -> LlmStatusResponse:
        return await self._model(
            LlmStatusResponse, method="put", path="llm", body=request, timeout=timeout
        )

    async def generate_text(
        self, request: LlmTextRequest, *, timeout: float | None = None
    ) -> LlmTextResponse:
        return await self._model(
            LlmTextResponse, method="post", path="llm/text", body=request, timeout=timeout
        )
