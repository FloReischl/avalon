from app.api.schemas import AgentTokenResponse, UiConfigResponse, UserSettingsUpdateRequest

from ._base import ApiClientBase


class UiClient(ApiClientBase):
    async def get_config(self, *, timeout: float | None = None) -> UiConfigResponse:
        return await self._model(UiConfigResponse, method="get", path="ui/config", timeout=timeout)

    async def update_settings(
        self, request: UserSettingsUpdateRequest, *, timeout: float | None = None
    ) -> dict:
        return await self._json(method="put", path="ui/settings", body=request, timeout=timeout)

    async def get_token(
        self, *, agent_id: int | None = None, agent_key: str | None = None,
        timeout: float | None = None,
    ) -> AgentTokenResponse:
        if agent_id is None and agent_key is None:
            raise ValueError("agent_id or agent_key is required")
        if agent_id is not None and agent_key is not None:
            raise ValueError("agent_id and agent_key are mutually exclusive")
        params = {"agent_id": agent_id} if agent_id is not None else {"agent_key": agent_key}
        return await self._model(
            AgentTokenResponse, method="get", path="ui/token", params=params, timeout=timeout
        )
