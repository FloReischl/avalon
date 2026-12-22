"""MCP access to stored tool-result Markdown."""

from typing import Annotated
import logging

from mcp.server import MCPServer
from pydantic import Field

from avalon.backend.config import settings
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.text_limits import limit_characters
from avalon.shared.service_models import ToolCallResultPage

logger = logging.getLogger(__name__)


def register_tool_result_tools(mcp: MCPServer, repository: ToolCallRepository) -> None:
    @mcp.tool(name="fetch_tool_call_result")
    async def fetch_tool_call_result(
        id: str,
        offset_characters: Annotated[int, Field(ge=0)] = 0,
        max_characters: Annotated[int, Field(gt=0)] = settings.tool_result_max_chars,
    ) -> ToolCallResultPage:
        """Read a bounded section of a stored result by its ID."""
        result = repository.get_by_external_id(id)
        if result is None:
            raise ValueError(f"Unknown tool result: {id}")
        content = repository.fetch_markdown(result)
        page = limit_characters(
            content[offset_characters:], max_characters, settings.tool_result_backwalk_fraction,
        )
        next_offset = offset_characters + len(page)
        logger.info("Read tool result %s at offset %s: %s characters", id, offset_characters, len(page))
        return ToolCallResultPage(
            content=page, total_length=len(content), offset_characters=offset_characters,
            returned_characters=len(page), has_more=next_offset < len(content), next_offset=next_offset,
        )
