from ._base import ApiClientBase


class AssetsClient(ApiClientBase):
    async def get_companion_greeting(self, *, timeout: float | None = None) -> bytes:
        return await self._bytes(path="assets/companion/greeting", timeout=timeout)

    async def get_companion_image(self, *, key: str, timeout: float | None = None) -> bytes:
        return await self._bytes(path=f"assets/companion/images/{key}", timeout=timeout)

    async def get_agent_portrait(
        self, *, agent_key: str, timeout: float | None = None
    ) -> bytes:
        return await self._bytes(
            path=f"assets/portraits/agents/{agent_key}", timeout=timeout
        )

    async def get_user_portrait(self, *, timeout: float | None = None) -> bytes:
        return await self._bytes(path="assets/portraits/user", timeout=timeout)
