from ._base import ApiClientBase
# from .models import AgentResponse
from app.api.schemas import AgentResponse


class AgentsClient(ApiClientBase):
    async def get_all(self, *, timeout: float | None = None) -> list[AgentResponse]: 
        return await self._models(AgentResponse, method='get', path='agents', timeout=timeout)
