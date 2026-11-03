"""MCP tools for an agent's persistent long-term memories."""

from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, StrictInt, StrictStr

from app.mcp.security import current_agent_id
from app.persistence.memory_repository import _UNSET
from app.persistence.models import Memory
from app.services.memories import MemoryService


def _memory_response(memory: Memory, similarity: float | None = None) -> dict[str, Any]:
    response: dict[str, Any] = {
        "id": memory.id,
        "content": memory.content,
        "category": memory.category,
        "tags": memory.tags,
        "created_at": memory.created_at.isoformat() + "Z",
        "updated_at": memory.updated_at.isoformat() + "Z",
    }
    if similarity is not None:
        response["similarity"] = similarity
    return response


def _agent_id() -> int:
    agent_id = current_agent_id.get()
    if agent_id is None:
        raise RuntimeError("Memory tools require an authenticated agent.")
    return agent_id


def register_memory_tools(mcp: MCPServer, service: MemoryService) -> None:
    """Register memory tools, deriving ownership from the MCP request context."""

    @mcp.tool(name="memories.save_memory")
    async def save_memory(
        content: StrictStr,
        category: StrictStr | None = None,
        tags: list[StrictStr] | None = None,
    ) -> dict[str, Any]:
        """Store a new persistent memory for the current agent."""
        if not content.strip():
            raise ToolError("Memory content must not be empty.")
        memory = await service.create(_agent_id(), content, category, tags)
        return _memory_response(memory)

    @mcp.tool(name="memories.search_memories")
    async def search_memories(
        query: StrictStr,
        category: StrictStr | None = None,
        tags: list[StrictStr] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Find semantically relevant persistent memories for the current agent."""
        if not query.strip():
            raise ToolError("Memory query must not be empty.")
        matches = await service.search(_agent_id(), query, category, tags)
        return {"memories": [_memory_response(memory, similarity) for memory, similarity in matches]}

    @mcp.tool(name="memories.update_memory")
    async def update_memory(
        id: StrictInt,
        content: StrictStr,
        category: StrictStr | None = Field(default_factory=lambda: _UNSET),
        tags: list[StrictStr] | None = None,
    ) -> dict[str, Any]:
        """Replace a memory's content and optionally replace its metadata."""
        if not content.strip():
            raise ToolError("Memory content must not be empty.")
        memory = await service.update(_agent_id(), id, content, category, tags)
        return _memory_response(memory)

    @mcp.tool(name="memories.forget_memory")
    async def forget_memory(id: StrictInt) -> dict[str, int | bool]:
        """Permanently delete one persistent memory of the current agent."""
        await service.delete(_agent_id(), id)
        return {"id": id, "deleted": True}
