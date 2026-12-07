"""MCP tools for an agent's persistent long-term memories."""

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, StrictInt, StrictStr

from avalon.backend.mcp.security import current_agent_id
from avalon.backend.persistence.memory_repository import _UNSET
from avalon.backend.services.memories import MemoryService
from avalon.shared.service_models import MemoryDeletionResponse, MemoryResponse, MemorySearchResponse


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
    ) -> MemoryResponse:
        """Store a new persistent memory for the current agent."""
        if not content.strip():
            raise ToolError("Memory content must not be empty.")
        return await service.create(_agent_id(), content, category, tags)

    @mcp.tool(name="memories.search_memories")
    async def search_memories(
        query: StrictStr,
        category: StrictStr | None = None,
        tags: list[StrictStr] | None = None,
    ) -> MemorySearchResponse:
        """Find semantically relevant persistent memories for the current agent."""
        if not query.strip():
            raise ToolError("Memory query must not be empty.")
        return await service.search(_agent_id(), query, category, tags)

    @mcp.tool(name="memories.update_memory")
    async def update_memory(
        id: StrictInt,
        content: StrictStr,
        category: StrictStr | None = Field(default_factory=lambda: _UNSET),
        tags: list[StrictStr] | None = None,
    ) -> MemoryResponse:
        """Replace a memory's content and optionally replace its metadata."""
        if not content.strip():
            raise ToolError("Memory content must not be empty.")
        return await service.update(_agent_id(), id, content, category, tags)

    @mcp.tool(name="memories.forget_memory")
    async def forget_memory(id: StrictInt) -> MemoryDeletionResponse:
        """Permanently delete one persistent memory of the current agent."""
        await service.delete(_agent_id(), id)
        return MemoryDeletionResponse(id=id, deleted=True)
