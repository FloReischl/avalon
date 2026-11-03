"""Asynchronous client for HITL integration tests against a running Avalon backend."""

from typing import Any

import json
import httpx
import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client


DEFAULT_BASE_URL = "http://192.168.178.60:8095"


def _validate_agent_identity(agent_id: int | None, agent_key: str | None) -> None:
    if (agent_id is None) == (agent_key is None):
        raise ValueError("Provide exactly one of agent_id or agent_key.")

async def _get_token_for_agent(http: httpx.AsyncClient, agent_id: int) -> str:
    response = await http.get("/api/v1/ui/token", params={"agent_id": agent_id})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("agentBearerToken"), str):
        raise ValueError("Token response does not contain a string agentBearerToken.")
    return data["agentBearerToken"]


async def _get_bearer_token(
    http: httpx.AsyncClient, *, agent_id: int | None, agent_key: str | None
) -> str:
    _validate_agent_identity(agent_id, agent_key)
    if agent_id is not None:
        return await _get_token_for_agent(http, agent_id)

    bootstrap_token = await _get_token_for_agent(http, 1)
    response = await http.get(
        "/api/v1/agents", headers={"Authorization": f"Bearer {bootstrap_token}"}
    )
    response.raise_for_status()
    agents = response.json()
    if not isinstance(agents, list):
        raise ValueError("Agent response is not a list.")

    for agent in agents:
        if isinstance(agent, dict) and agent.get("key") == agent_key:
            resolved_agent_id = agent.get("id")
            if isinstance(resolved_agent_id, int):
                return await _get_token_for_agent(http, resolved_agent_id)
            raise ValueError(f"Agent {agent_key!r} has no numeric id.")

    raise ValueError(f"Agent with key {agent_key!r} was not found.")


async def get_bearer_token(
    *,
    agent_id: int | None = None,
    agent_key: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
) -> str:
    """Obtain the existing Avalon bearer token for one agent identity."""
    _validate_agent_identity(agent_id, agent_key)
    async with httpx.AsyncClient(base_url=base_url) as http:
        return await _get_bearer_token(http, agent_id=agent_id, agent_key=agent_key)

def _tool_result_json(result: Any) -> Any:
    text_parts = [
        content.text
        for content in result.content
        if getattr(content, "type", None) == "text"
    ]
    if not text_parts:
        raise RuntimeError("Serena tool call returned no text payload.")
    return json.loads("\n".join(text_parts))


class HITLTestClient:
    """Context-managed REST and MCP client for one Avalon agent."""

    def __init__(
        self,
        *,
        agent_id: int | None = None,
        agent_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        _validate_agent_identity(agent_id, agent_key)
        self._agent_id = agent_id
        self._agent_key = agent_key
        self._base_url = base_url.rstrip("/")
        self._http: httpx.AsyncClient | None = None
        self._bearer_token: str | None = None

    async def __aenter__(self) -> "HITLTestClient":
        self._http = httpx.AsyncClient(base_url=self._base_url)
        try:
            self._bearer_token = await _get_bearer_token(
                self._http, agent_id=self._agent_id, agent_key=self._agent_key
            )
        except BaseException:
            await self._http.aclose()
            self._http = None
            raise
        self._http.headers["Authorization"] = f"Bearer {self._bearer_token}"
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._http is not None:
            await self._http.aclose()

    @property
    def _active_http(self) -> httpx.AsyncClient:
        if self._http is None:
            raise RuntimeError("HITLTestClient must be used with async with.")
        return self._http

    async def get(self, path: str, **kwargs: Any) -> httpx.Response:
        response = await self._active_http.get(path, **kwargs)
        response.raise_for_status()
        return response

    async def post(self, path: str, **kwargs: Any) -> httpx.Response:
        response = await self._active_http.post(path, **kwargs)
        response.raise_for_status()
        return response

    async def call_tool(self, name: str, arguments: dict | None = None, handle_errors: bool = True) -> Any:
        if self._bearer_token is None:
            raise RuntimeError("HITLTestClient must be used with async with.")
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {self._bearer_token}"}
        ) as http:
            transport = streamable_http_client(f"{self._base_url}/mcp", http_client=http)
            async with Client(transport) as client:
                result = await client.call_tool(name, arguments)
                if result.is_error:
                    raise MCPError(99, f"Error while MCP tool-call '{name}': {result.content}")
                return result

    async def call_tool_json(self, name: str, arguments: dict | None = None) -> dict | list:
        raw = await self.call_tool(name, arguments, True)
        return _tool_result_json(raw)
