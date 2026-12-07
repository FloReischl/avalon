from collections.abc import AsyncIterator
from ._base import ApiClientBase
from avalon.shared.api_schemas import LogSnapshot

class AdminClient(ApiClientBase):
    async def get_logs(self, *, timeout: float | None = None) -> LogSnapshot:
        return await self._model(LogSnapshot, method='get', path='admin/logs', timeout=timeout)

    
    async def stream_logs(self, *, after: int, timeout: float | None = None) -> AsyncIterator[bytes]:
        async for chunk in self._stream(path='admin/logs/stream', params={'after': after}, timeout=timeout): 
            yield chunk
