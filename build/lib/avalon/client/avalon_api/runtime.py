from ._base import ApiClientBase


class RuntimeClient(ApiClientBase):
    async def warm_up(self, *, timeout: float | None = None) -> None:
        await self._empty(method="post", path="runtime/warm-up", timeout=timeout)
