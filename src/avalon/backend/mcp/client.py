"""HTTP MCP client used by the production tool runner."""

import uuid
from collections.abc import Awaitable, Callable
from typing import TypeVar

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from avalon.backend.user_config import initialize_user_config
from avalon.backend.mcp.security import bearer_token_for_agent
from avalon.backend.services.inference_queue import current_inference_turn


Result = TypeVar("Result")


class HttpMcpToolClient:
    _REQUEST_TIMEOUT_SECONDS = 60 * 60

    def __init__(self, agent_id: int, chat_id: int | None = None, non_interactive: bool = False) -> None:
        self._agent_id = agent_id
        self._chat_id = chat_id
        turn = current_inference_turn.get()
        self._invocation_id = turn.invocation_id if turn is not None else str(uuid.uuid4())
        self._non_interactive = non_interactive

    async def _request(self, operation: Callable[[Client], Awaitable[Result]]) -> Result:
        headers = {"Authorization": f"Bearer {bearer_token_for_agent(self._agent_id)}"}
        turn = current_inference_turn.get()
        if turn is not None:
            headers["X-Avalon-Invocation-ID"] = turn.invocation_id
        if self._non_interactive:
            headers["X-Avalon-Non-Interactive"] = "true"
        async with httpx2.AsyncClient(
            headers=headers, timeout=self._REQUEST_TIMEOUT_SECONDS
        ) as http:
            transport = streamable_http_client(
                f"{initialize_user_config().hosting.base_url}/mcp", http_client=http
            )
            async with Client(transport) as client:
                return await operation(client)

    async def list_tools(self) -> list[dict[str, object]]:
        response = await self._request(lambda client: client.list_tools())
        return [{"type": "function", "function": {"name": tool.name, "description": tool.description or "", "parameters": tool.input_schema}} for tool in response.tools]

    async def call_tool(self, name: str, arguments: dict[str, object]) -> object:
        turn = current_inference_turn.get()
        invocation_id = turn.invocation_id if turn is not None else self._invocation_id
        meta = None if self._chat_id is None else {
            "avalon/execution_context": {
                "chat_id": self._chat_id,
                "invocation_id": invocation_id,
            }
        }
        result = await self._request(lambda client: client.call_tool(name, arguments, meta=meta))
        return result.model_dump(mode="json", exclude_none=True)
