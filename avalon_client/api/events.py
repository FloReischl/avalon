from collections.abc import AsyncIterator
from ._base import ApiClientBase
class EventsClient(ApiClientBase):
 async def stream(self, *, timeout: float | None = None) -> AsyncIterator[bytes]:
  async for chunk in self._stream(path='events', timeout=timeout): yield chunk
