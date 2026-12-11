"""MCP recall contract and authorization mapping."""

import asyncio
import logging
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp.server.mcpserver.exceptions import ToolError
from avalon.backend.authorization.permissions import MemoriesRecallPermission
from avalon.backend.mcp.recall_memory import register_recall_memory_tool
from avalon.backend.mcp.security import current_agent_id
from avalon.backend.mcp.server import AuthorizedMcpServer
from avalon.backend.persistence.models import PermissionSet


def test_recall_contract_context_and_logging(caplog):
    mcp = MCPServer("test")
    repo = Mock()
    repo.get_chat.return_value = SimpleNamespace(agent_id=7)
    service = Mock(search=AsyncMock())
    service.search.return_value = [{"session_id": 4, "title": "Projekt", "hits": [
        {"messages": [{"message_id": 5}, {"message_id": 6}]}]}]
    register_recall_memory_tool(mcp, service, repo)
    tools = asyncio.run(mcp.list_tools())
    tool = next(t for t in tools if t.name == "recall_memory")
    assert set(tool.input_schema["properties"]) == {"query", "days_back", "max_results"}
    context = Context(request_context=SimpleNamespace(meta={"avalon/execution_context": {"chat_id": 42}}))
    token = current_agent_id.set(7)
    try:
        with caplog.at_level(logging.DEBUG, logger="avalon.backend.mcp.recall_memory"):
            result = asyncio.run(mcp.call_tool("recall_memory", {"query": "Projekt Solar", "days_back": -1}, context))
    finally:
        current_agent_id.reset(token)
    assert not result.is_error
    assert service.search.call_args.args == ("Projekt Solar", 42, 7, datetime(2000, 1, 1), 5)
    assert "aktuellen" in result.content[0].text.lower() or "aktuelle" in result.content[0].text.lower()
    assert "message_ids=[5, 6]" in caplog.text
    assert "Projekt Solar" in caplog.text


def test_recall_rejects_mismatched_agent_and_invalid_inputs():
    mcp = MCPServer("test")
    repo = Mock()
    repo.get_chat.return_value = SimpleNamespace(agent_id=8)
    service = Mock()
    register_recall_memory_tool(mcp, service, repo)
    context = Context(request_context=SimpleNamespace(meta={"avalon/execution_context": {"chat_id": 42}}))
    token = current_agent_id.set(7)
    try:
        for arguments in ({"query": "Test"}, {"query": "Test", "days_back": "viele"},
                          {"query": "Test", "max_results": 0}):
            with pytest.raises(ToolError):
                asyncio.run(mcp.call_tool("recall_memory", arguments, context))
    finally:
        current_agent_id.reset(token)
    service.search.assert_not_called()


def test_recall_has_own_permission_mapping():
    repository = Mock()
    repository.get_permission_catalog_id.return_value = 31
    assert AuthorizedMcpServer._resolve_permission("recall_memory", repository) == ("memories", "recall", 31)
    repository.get_permission_catalog_id.assert_called_once_with("memories", "recall")
    permission = MemoriesRecallPermission()
    assert permission.allows(PermissionSet(scope="[]"), ["recall"])
    assert not permission.allows(PermissionSet(scope='["manage"]'), ["recall"])


def test_recall_discovery_requires_recall_permission(monkeypatch):
    import avalon.backend.mcp.server as server_module

    class Engine:
        def dispose(self):
            pass

    class Permissions:
        def __init__(self, _):
            pass

        def get_permission_set_catalog_ids(self, agent_id):
            return {31} if agent_id == 7 else set()

        def get_permission_catalog_id(self, context, key):
            return 31 if (context, key) == ("memories", "recall") else None

    monkeypatch.setattr(server_module, "AuthorizationRepository", Permissions)
    monkeypatch.setattr(server_module, "create_database_engine", Engine)
    monkeypatch.setattr(server_module, "create_session_factory", lambda _: None)
    server = server_module.create_mcp_server(web_search_service=Mock(), web_content_service=Mock(),
                                              recall_service=Mock(), recall_repository=Mock())
    for agent_id, expected in ((7, True), (8, False)):
        token = current_agent_id.set(agent_id)
        try:
            names = [tool.name for tool in asyncio.run(server.list_tools())]
            assert ("recall_memory" in names) is expected
        finally:
            current_agent_id.reset(token)
