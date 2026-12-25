"""Generic MCP-backed LLM tool loop."""

import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from avalon.backend.persistence.chat_repository import ChatRepository


LOAD_TOOLS = {
    "type": "function",
    "function": {
        "name": "load_tool_definitions",
        "description": "Load the definitions of MCP tools by name before calling them.",
        "parameters": {
            "type": "object",
            "properties": {
                "names": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["names"],
        },
    },
}


class McpToolClient(Protocol):
    async def list_tools(self) -> list[dict[str, object]]: ...

    async def call_tool(self, name: str, arguments: dict[str, object]) -> object: ...


class ToolRunner:
    """Resolve LLM tool calls through MCP without capability knowledge."""

    _tool_definition_cache: dict[int, list[dict[str, object]]] = {}

    def __init__(self, runtime, mcp_client_factory, repository: "ChatRepository | None" = None) -> None:
        self._runtime = runtime
        self._mcp_client_factory = mcp_client_factory
        self._repository = repository

    async def stream_response(
        self, agent_id: int, messages: list[dict[str, str]], source_label: str, chat_id: int,
        *, think_mode: bool | None = None,
    ) -> AsyncIterator[str]:
        del source_label
        client = self._mcp_client_factory(agent_id, chat_id)
        available_tools = await self._tools_for_agent(agent_id, client)
        definitions = {tool["function"]["name"]: tool for tool in available_tools}
        overview = [
            {"name": tool["function"]["name"], "description": tool["function"].get("description", "")}
            for tool in available_tools
        ]
        tools = [LOAD_TOOLS]
        tool_messages: list[dict[str, object]] = [
            {"role": "system", "content": "Available MCP tools (load their definitions before calling them): "
             + json.dumps(overview, ensure_ascii=False)},
            *messages,
        ]
        tool_result_cache: dict[str, object] = {}
        for _ in range(10):
            content_chunks: list[str] = []
            calls: list[object] = []

            async for response in self._runtime.generate_tool_response_stream(
                tool_messages, tools,
                **({"think_mode": think_mode} if think_mode is not None else {}),
            ):
                content = response.get("content")
                if content is not None and not isinstance(content, str):
                    raise RuntimeError("Ollama returned invalid assistant content.")
                if content:
                    content_chunks.append(content)
                    yield content

                response_calls = response.get("tool_calls")
                if response_calls is not None:
                    if not isinstance(response_calls, list):
                        raise RuntimeError("Ollama returned invalid tool calls.")
                    calls.extend(response_calls)

            if not calls:
                if not content_chunks:
                    raise RuntimeError("Ollama returned no assistant content.")
                return

            tool_messages.append(
                {
                    "role": "assistant",
                    "content": "".join(content_chunks),
                    "tool_calls": calls,
                }
            )
            for call in calls:
                name, arguments = self._parse_call(call)
                if name == "load_tool_definitions":
                    names = arguments.get("names")
                    if not isinstance(names, list) or not all(isinstance(item, str) for item in names):
                        result = {"error": "names must be a list of tool names"}
                    else:
                        loaded = {tool["function"]["name"] for tool in tools}
                        errors = []
                        for requested in names:
                            if requested not in definitions:
                                errors.append({"name": requested, "error": "Tool not available"})
                            elif requested not in loaded:
                                tools.append(definitions[requested])
                                loaded.add(requested)
                        result = {"loaded": [item for item in names if item in definitions], "errors": errors}
                    tool_messages.append({"role": "tool", "content": json.dumps(result, ensure_ascii=False)})
                    continue
                cache_key = json.dumps(
                    {"name": name, "arguments": arguments},
                    ensure_ascii=False,
                    sort_keys=True,
                )
                if cache_key not in tool_result_cache:
                    try:
                        result = await client.call_tool(name, arguments)
                    except Exception as exc:
                        raise RuntimeError("MCP tools/call failed.") from exc
                    if name in {"web.serp_search", "web.ai_search", "tavily.search"} and not self._is_error_result(result):
                        self._persist_web_search_result(chat_id, name, result)
                    tool_result_cache[cache_key] = result
                tool_messages.append(
                    {
                        "role": "tool",
                        "content": json.dumps(
                            tool_result_cache[cache_key], ensure_ascii=False
                        ),
                    }
                )
        raise RuntimeError("Tool calling exceeded ten iterations.")

    @classmethod
    async def _tools_for_agent(
        cls, agent_id: int, client: McpToolClient
    ) -> list[dict[str, object]]:
        if agent_id not in cls._tool_definition_cache:
            try:
                cls._tool_definition_cache[agent_id] = await client.list_tools()
            except Exception as exc:
                raise RuntimeError("MCP tools/list failed.") from exc
        return cls._tool_definition_cache[agent_id]

    @staticmethod
    def _parse_call(call: object) -> tuple[str, dict[str, object]]:
        if not isinstance(call, dict):
            raise RuntimeError("Invalid Ollama tool call.")
        function = call.get("function")
        if not isinstance(function, dict):
            raise RuntimeError("Invalid Ollama tool call.")
        name, arguments = function.get("name"), function.get("arguments")
        if not isinstance(name, str) or not isinstance(arguments, dict):
            raise RuntimeError("Invalid Ollama tool call.")
        return name, arguments

    def _persist_web_search_result(self, chat_id: int, tool: str, result: object) -> None:
        if self._repository is None:
            return
        self._repository.add_technical_message(
            chat_id,
            type="tool_result",
            tool=tool,
            display=False,
            context=True,
            messages=json.dumps(result, ensure_ascii=False),
        )

    @staticmethod
    def _is_error_result(result: object) -> bool:
        return isinstance(result, dict) and (
            result.get("is_error") is True or result.get("isError") is True
        )
