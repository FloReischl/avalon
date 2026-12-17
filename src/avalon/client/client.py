"""Public Avalon client entry point."""

import asyncio
from typing import Any

from avalon.backend.user_config import initialize_user_config

from avalon.client.avalon_api import AvalonApiClient
from avalon.client.http import AvalonHttpClient
from avalon.client.avalon_mcp import AvalonMcpClient


class AvalonClient:
    """Context-managed asynchronous client for Avalon REST and MCP endpoints."""

    def __init__(
        self,
        agent_key: str | None = None,
        bearer_token: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        if agent_key is not None and bearer_token is not None:
            raise ValueError("agent_key and bearer_token are mutually exclusive.")
        self._agent_key = agent_key
        self._bearer_token = bearer_token
        self._token_lock = asyncio.Lock()
        self.http = AvalonHttpClient(
            base_url=base_url or initialize_user_config().hosting.base_url,
            timeout=timeout,
            token_provider=self._get_bearer_token,
            default_headers=default_headers,
        )
        self.api = AvalonApiClient(self.http)
        self.mcp = AvalonMcpClient(self.http)

    @property
    def agent_key(self) -> str | None:
        return self._agent_key

    async def _get_bearer_token(self) -> str | None:
        async with self._token_lock:
            if self._bearer_token is not None:
                return self._bearer_token
            if self._agent_key is None:
                return None
            response = await self.http.request_api_json(
                sub_path="ui/token", method="get", params={"agent_key": self._agent_key}, include_auth=False
            )
            self._bearer_token = response["agentBearerToken"]
            return self._bearer_token

    async def __aenter__(self) -> "AvalonClient":
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def close(self) -> None:
        """Release all underlying transport resources."""
        await self.http.close()


if __name__ == "__main__":
    # client = AvalonClient(agent_key="default")
    # agents = asyncio.run(client.api.agents.get_all())

    client = AvalonClient(agent_key="news")
    asyncio.run(client.mcp.content.create_audio("Hallo Flo vom Test Client.", "/tmp/avalon/test.mp3", "annett"))
    print("done")
