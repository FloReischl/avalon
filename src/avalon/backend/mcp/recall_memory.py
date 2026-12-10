"""MCP access to historical Avalon chats."""

import logging
from datetime import datetime, time, timedelta, timezone
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, StrictInt, StrictStr

from avalon.backend.mcp.security import current_agent_id
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.services.recall_memory import RecallMemoryService

logger = logging.getLogger(__name__)


def register_recall_memory_tool(
    mcp: MCPServer, service: RecallMemoryService, repository: ChatRepository,
) -> None:
    @mcp.tool(name="recall_memory")
    async def recall_memory(
        query: StrictStr,
        ctx: Context,
        days_back: Annotated[StrictInt, Field(ge=-1)] = 100,
        limit_chats: Annotated[StrictInt, Field(ge=1)] = 5,
    ) -> dict:
        """Search prior Avalon conversations when the user refers to past discussions,
        decisions, their hardware, projects, configurations or personal preferences
        absent from the current conversation. Do not call for general knowledge or
        small talk. Use two to four concise keywords, not a complete question.
        """
        logger.info("tool=recall_memory query=%r days_back=%s limit_chats=%s", query, days_back, limit_chats)
        if not query.strip():
            raise ToolError("Recall query must not be empty.")
        execution_context = (ctx.request_context.meta or {}).get("avalon/execution_context")
        if not isinstance(execution_context, dict) or type(execution_context.get("chat_id")) is not int:
            raise ToolError("recall_memory requires Avalon chat context.")
        agent_id = current_agent_id.get()
        chat_id = execution_context["chat_id"]
        chat = repository.get_chat(chat_id)
        if agent_id is None or chat is None or chat.agent_id != agent_id:
            raise ToolError("recall_memory requires the agent assigned to the current chat.")

        now = datetime.now().astimezone()
        if days_back == -1:
            since = datetime(2000, 1, 1)
        elif days_back == 0:
            since = datetime.combine(now.date(), time.min, tzinfo=now.tzinfo).astimezone(timezone.utc).replace(tzinfo=None)
        else:
            since = (now - timedelta(days=days_back)).astimezone(timezone.utc).replace(tzinfo=None)
        results = service.search(query, chat_id, agent_id, since, limit_chats)
        for result in results:
            ids = [message["message_id"] for hit in result["hits"] for message in hit["messages"]]
            logger.debug("recall_memory chat_id=%s title=%r message_ids=%s", result["session_id"], result["title"], ids)
        return {
            "guidance": "Der aktuelle Chat-Kontext hat Vorrang. Bei widersprüchlichen Recall-Treffern hat der neuere Stand Vorrang; benenne den zeitlichen Verlauf transparent.",
            "chats": results,
        }
