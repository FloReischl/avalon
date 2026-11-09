"""Shared helpers for typed MCP namespaces."""

from typing import Any, TypeVar

from pydantic import BaseModel, TypeAdapter

from avalon_client.http import AvalonHttpClient

ModelT = TypeVar("ModelT", bound=BaseModel)


class McpClientBase:
    def __init__(self, http: AvalonHttpClient) -> None:
        self._http = http

    async def _call(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> Any:
        payload = TypeAdapter(dict[str, Any]).dump_python(arguments, mode="json")
        return await self._http.request_mcp_json("call_tool", tool, payload, timeout=timeout)

    async def _model(
        self, model: type[ModelT], tool: str, arguments: dict[str, Any], *, timeout: float | None = None
    ) -> ModelT:
        return model.model_validate(await self._call(tool, arguments, timeout=timeout))

    async def _result(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> Any:
        return (await self._call(tool, arguments, timeout=timeout))["result"]

    async def _empty(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> None:
        await self._call(tool, arguments, timeout=timeout)
