"""MCP server construction for the integrated Avalon backend."""

import logging
from typing import Any

from mcp_types import CallToolResult
from mcp.server import MCPServer

from app.authorization.guard import PermissionGuard
from app.authorization.exceptions import PermissionDenied
from app.authorization.permissions import build_permission_registry
from app.authorization.runtime import get_authorization_request_manager
from app.config import settings
from app.mcp.music import register_music_tools
from app.mcp.web import register_web_tools
from app.mcp.workflow import register_workflow_tools
from app.mcp.content import register_content_tools
from app.mcp.file import register_file_tools
from app.mcp.mail import register_mail_tools
from app.mcp.memories import register_memory_tools
from app.persistence.music_repository import MusicRepository
from app.services.music import MusicService
from app.services.web_search import WebSearchService
from app.services.web_content import WebContentService
from app.services.tavily_news import TavilyNewsService
from app.services.audio_creation import AudioCreationService
from app.persistence.authorization_repository import AuthorizationRepository
from app.persistence.database import create_database_engine, create_session_factory
from app.mcp.security import current_agent_id, current_non_interactive
from app.services.workflows import WorkflowService
from app.services.file_copy import FileCopyService
from app.authorization.permissions import FileCopyPermission
from app.mail.gmail import GmailMailProvider
from app.mail.manager import MailProviderManager
from app.state import get_avalon_state
from app.services.memories import MemoryService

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
        """Authorize every HTTP MCP capability call before delegation."""
        logger.info(f"call_tool: '{name}'. arguments: {str(arguments)}")

        agent_id = current_agent_id.get()
        if agent_id is None:
            return await super().call_tool(name, arguments, context)
        try:
            permission_context, permission_key = name.split(".", 1)
        except ValueError as exc:
            raise ValueError(f"MCP tool {name!r} has no permission mapping.") from exc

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
            items = permission.items(arguments)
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
        if name.startswith("memories."):
            permission_catalog_id = repository.get_permission_catalog_id("memories", "manage")
            return (
                ("memories", "manage", permission_catalog_id)
                if permission_catalog_id is not None
                else None
            )
        if name in {"web.news_search", "web.news_get_content"}:
            permission_catalog_id = repository.get_permission_catalog_id("web", "news")
            return (
                ("web", "news", permission_catalog_id)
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
    *,
    web_search_service: WebSearchService,
    web_content_service: WebContentService,
    tavily_news_service: TavilyNewsService | None = None,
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
    )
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
    return mcp
