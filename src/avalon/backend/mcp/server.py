"""MCP server construction for the integrated Avalon backend."""

import logging
from typing import Any

from mcp_types import CallToolResult
from mcp.server import MCPServer

from avalon.backend.authorization.guard import PermissionGuard
from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.authorization.permissions import build_permission_registry
from avalon.backend.authorization.runtime import get_authorization_request_manager
from avalon.backend.config import settings
from avalon.backend.mcp.music import register_music_tools
from avalon.backend.mcp.web import register_web_tools
from avalon.backend.mcp.tool_results import register_tool_result_tools
from avalon.backend.mcp.workflow import register_workflow_tools
from avalon.backend.mcp.content import register_content_tools
from avalon.backend.mcp.file import register_file_tools
from avalon.backend.mcp.mail import register_mail_tools
from avalon.backend.mcp.memories import register_memory_tools
from avalon.backend.mcp.recall_memory import register_recall_memory_tool
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.persistence.music_repository import MusicRepository
from avalon.backend.services.music import MusicService
from avalon.backend.services.web_search import WebSearchService
from avalon.backend.services.web_content import WebContentService
from avalon.backend.services.tavily_news import TavilyNewsService
from avalon.backend.services.audio_creation import AudioCreationService
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.mcp.security import current_agent_id, current_non_interactive, current_invocation_id
from avalon.backend.services.inference_queue import current_inference_turn, inference_queue
from avalon.backend.services.workflows import WorkflowService
from avalon.backend.services.file_copy import FileCopyService
from avalon.backend.authorization.permissions import FileCopyPermission
from avalon.backend.mail.gmail import GmailMailProvider
from avalon.backend.mail.manager import MailProviderManager
from avalon.backend.state import get_avalon_state
from avalon.backend.services.memories import MemoryService
from avalon.backend.services.recall_memory import RecallMemoryService
from avalon.backend.services.tool_summary import ToolSummaryService

logger = logging.getLogger(__name__)

LLM_HIDDEN_TOOLS = { 
    "mail.get_mails",
    "mail.set_categories_batch", 
}

class AuthorizedMcpServer(MCPServer):
    """Central agent-based discovery and authorization for MCP tools."""

    async def list_tools(self):
        logger.info("list_tools")

        tools = await super().list_tools()
        agent_id = current_agent_id.get()
        if agent_id is None:
            return tools
        engine = create_database_engine()
        try:
            repository = AuthorizationRepository(create_session_factory(engine))
            allowed = self._permission_set_catalog_ids(agent_id, repository)
            return [
                tool
                for tool in tools
                if not tool.name in LLM_HIDDEN_TOOLS 
                    and (resolved := self._resolve_permission(tool.name, repository)) is not None
                and resolved[2] in allowed
            ]
        finally:
            engine.dispose()

    async def call_tool(self, name: str, arguments: dict[str, Any], context=None):
        request = context.request_context.request if context is not None else None
        invocation_id = (
            request.headers.get("X-Avalon-Invocation-ID")
            if request is not None else current_invocation_id.get()
        )
        logger.debug("Queue request: MCP tool=%s invocation=%s request_present=%s", name, invocation_id, request is not None)
        turn, owner = await inference_queue.acquire(invocation_id)
        token = current_inference_turn.set(turn)
        try:
            try:
                result = await self._call_tool_authorized(name, arguments, context)
            except BaseException:
                if owner:
                    await turn.finish()
                raise
            if owner:
                completed_turns = request.scope.get("avalon.completed_mcp_turns") if request is not None else None
                if completed_turns is None:
                    await turn.finish()
                else:
                    completed_turns.append(turn)
                    owner = False
            return result
        finally:
            current_inference_turn.reset(token)
            inference_queue.release(turn, owner)

    async def _call_tool_authorized(self, name: str, arguments: dict[str, Any], context=None):
        """Authorize every HTTP MCP capability call before delegation."""
        logger.info(f"call_tool: '{name}'. arguments: {str(arguments)}")

        agent_id = current_agent_id.get()
        if agent_id is None:
            return await super().call_tool(name, arguments, context)
        engine = create_database_engine()
        try:
            repository = AuthorizationRepository(create_session_factory(engine))
            resolved = self._resolve_permission(name, repository)
            if resolved is None:
                raise PermissionDenied(f"{name} is not grantable for agent.")
            permission_context, permission_key, permission_catalog_id = resolved
            registry = build_permission_registry()
            permission = registry.get(permission_context, permission_key)
            guard = PermissionGuard(
                repository,
                registry,
                get_authorization_request_manager(),
            )
            permission_arguments = (
                {"capability": name, "arguments": arguments}
                if (permission_context, permission_key) == ("web", "search")
                else arguments
            )
            items = permission.items(permission_arguments)
            capability = super().call_tool

            async def authorized_capability(approved_items: list[object]):
                approved_arguments = permission.approved_arguments(approved_items, arguments)
                if approved_arguments is None:
                    return CallToolResult(content=[])
                if name == "file.copy":
                    assert isinstance(permission, FileCopyPermission)
                    definition = repository.get_permission_set_by_catalog_id(
                        agent_id, permission_catalog_id
                    )
                    assert definition is not None
                    scope = permission.scope_for(definition, approved_items)
                    if scope is None:
                        raise PermissionDenied("file.copy is not allowed by agent scope.")
                    self._file_copy_service.copy(
                        approved_arguments["source"], approved_arguments["destination"], scope
                    )
                    return CallToolResult(content=[])
                return await capability(name, approved_arguments, context)

            return await guard.execute(
                agent_id,
                permission_context,
                permission_key,
                items,
                authorized_capability,
                "MCP",
                permission_catalog_id=permission_catalog_id,
                interactive=not current_non_interactive.get(),
            )
        finally:
            engine.dispose()

    def _permission_set_catalog_ids(
        self, agent_id: int, repository: AuthorizationRepository
    ) -> set[int]:
        if not hasattr(self, "_permission_set_cache"):
            self._permission_set_cache: dict[int, set[int]] = {}
        cache = self._permission_set_cache
        if agent_id not in cache:
            cache[agent_id] = repository.get_permission_set_catalog_ids(agent_id)
        return cache[agent_id]

    @staticmethod
    def _resolve_permission(
        name: str, repository: AuthorizationRepository
    ) -> tuple[str, str, int] | None:
        if name == "recall_memory":
            permission_catalog_id = repository.get_permission_catalog_id("memories", "recall")
            return (("memories", "recall", permission_catalog_id)
                    if permission_catalog_id is not None else None)
        if name.startswith("memories."):
            permission_catalog_id = repository.get_permission_catalog_id("memories", "manage")
            return (
                ("memories", "manage", permission_catalog_id)
                if permission_catalog_id is not None
                else None
            )
        if name in {"web.serp_search", "web.httpx_fetch", "web.ai_search", "web.ai_fetch", "tavily.search", "tavily.extract", "fetch_tool_call_result"}:
            permission_catalog_id = repository.get_permission_catalog_id("web", "search")
            return (("web", "search", permission_catalog_id)
                    if permission_catalog_id is not None else None)
        if name in {"news.ai_search", "news.ai_fetch"}:
            permission_catalog_id = repository.get_permission_catalog_id("news", "search")
            return (
                ("news", "search", permission_catalog_id)
                if permission_catalog_id is not None
                else None
            )
        if name.startswith("mail."):
            key = "write" if name in {
                "mail.create_categories",
                "mail.set_categories",
                "mail.set_categories_batch",
                "mail.unset_categories",
            } else "read"
            permission_catalog_id = repository.get_permission_catalog_id("mail", key)
            return (
                ("mail", key, permission_catalog_id)
                if permission_catalog_id is not None
                else None
            )
        try:
            context, key = name.split(".", 1)
        except ValueError:
            return None
        permission_catalog_id = repository.get_permission_catalog_id(context, key)
        if permission_catalog_id is None:
            return None
        return context, key, permission_catalog_id


def create_mcp_server(
    service: MusicService | None = None,
    workflow_service: WorkflowService | None = None,
    audio_creation_service: AudioCreationService | None = None,
    file_copy_service: FileCopyService | None = None,
    mail_manager: MailProviderManager | None = None,
    memory_service: MemoryService | None = None,
    recall_service: RecallMemoryService | None = None,
    recall_repository: ChatRepository | None = None,
    *,
    web_search_service: WebSearchService,
    web_content_service: WebContentService,
    tavily_news_service: TavilyNewsService | None = None,
    tool_results: ToolCallRepository | None = None,
    tool_summary: ToolSummaryService | None = None,
) -> MCPServer:
    """Create the MCP server mounted by the FastAPI backend."""
    mcp = AuthorizedMcpServer("Avalon Backend")
    register_music_tools(
        mcp,
        service or MusicService(MusicRepository(settings.music_db_path)),
    )
    register_web_tools(
        mcp,
        web_search_service,
        web_content_service,
        tavily_news_service or TavilyNewsService(),
        tool_results=tool_results,
        tool_summary=tool_summary,
    )
    if tool_results is not None:
        register_tool_result_tools(mcp, tool_results)
    register_workflow_tools(mcp, workflow_service or WorkflowService())
    register_content_tools(mcp, audio_creation_service or AudioCreationService())
    mcp._file_copy_service = file_copy_service or FileCopyService()  # type: ignore[attr-defined]
    register_file_tools(mcp, mcp._file_copy_service)  # type: ignore[attr-defined]
    if mail_manager is None:
        def gmail_provider() -> GmailMailProvider:
            return GmailMailProvider()

        mail_manager = MailProviderManager(get_avalon_state, {"gmail": gmail_provider})
    register_mail_tools(mcp, mail_manager)
    if memory_service is not None:
        register_memory_tools(mcp, memory_service)
    if recall_service is not None and recall_repository is not None:
        register_recall_memory_tool(mcp, recall_service, recall_repository)
    return mcp
