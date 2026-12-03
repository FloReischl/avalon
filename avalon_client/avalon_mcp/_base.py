"""Shared helpers for typed MCP namespaces."""

from typing import Any, TypeVar

from pydantic import TypeAdapter

from avalon_client.http import AvalonHttpClient

ModelT = TypeVar("ModelT")


class McpClientBase:
    def __init__(self, http: AvalonHttpClient) -> None:
        self._http = http

    async def _call(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> Any:
        payload = TypeAdapter(dict[str, Any]).dump_python(arguments, mode="json")
        return await self._http.request_mcp_json("call_tool", tool, payload, timeout=timeout)

    async def _model(
        self, model: type[ModelT], tool: str, arguments: dict[str, Any], *, timeout: float | None = None
    ) -> ModelT:
        return TypeAdapter(model).validate_python(await self._call(tool, arguments, timeout=timeout))

    async def _models(
        self, model: type[ModelT], tool: str, arguments: dict[str, Any], *, timeout: float | None = None
    ) -> list[ModelT]:
        result = await self._result(tool, arguments, timeout=timeout)
        return TypeAdapter(list[model]).validate_python(result)

    async def _result(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> Any:
        return (await self._call(tool, arguments, timeout=timeout))["result"]

    async def _empty(self, tool: str, arguments: dict[str, Any], *, timeout: float | None = None) -> None:
        await self._call(tool, arguments, timeout=timeout)
