from app.api.schemas import HealthResponse

from ._base import ApiClientBase


class HealthClient(ApiClientBase):
    async def get(self, *, timeout: float | None = None) -> HealthResponse:
        response = await self._http.request(method="get", path="health", timeout=timeout)
        try:
            return HealthResponse.model_validate(response.json())
        finally:
            await response.aclose()
