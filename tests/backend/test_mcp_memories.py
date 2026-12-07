"""Contracts for MCP long-term-memory capabilities."""

import asyncio
import json
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.authorization.permissions import MemoriesManagePermission
from avalon.backend.mcp.memories import register_memory_tools
from avalon.backend.mcp.security import current_agent_id, current_non_interactive
from avalon.backend.mcp.server import create_mcp_server
import avalon.backend.mcp.server as mcp_server_module
from avalon.backend.persistence.models import Memory, PermissionGrant, PermissionSet
from avalon.backend.persistence.memory_repository import MemoryNotFoundError, _UNSET
from avalon.shared.service_models import MemoryResponse, MemorySearchResponse, MemorySearchResult
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError


class FakeMemoryService:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []
        self.memory = Memory(
            id=12,
            agent_id=7,
            content="Flo bevorzugt Fakten.",
            category="preferences",
            tags=["communication"],
            created_at=datetime(2026, 11, 3, 10, tzinfo=UTC).replace(tzinfo=None),
            updated_at=datetime(2026, 11, 3, 10, tzinfo=UTC).replace(tzinfo=None),
        )

    async def create(self, *args):
        self.calls.append(("create", *args))
        return MemoryResponse.from_memory(self.memory)

    async def search(self, *args):
        self.calls.append(("search", *args))
        return MemorySearchResponse(
            memories=[MemorySearchResult(**MemoryResponse.from_memory(self.memory).model_dump(), similarity=0.87)]
        )

    async def update(self, *args):
        self.calls.append(("update", *args))
        return MemoryResponse.from_memory(self.memory)

    async def delete(self, *args):
        self.calls.append(("delete", *args))


def test_memory_tools_expose_contracts_and_use_authenticated_agent() -> None:
    service = FakeMemoryService()
    server = MCPServer("test")
    register_memory_tools(server, service)  # type: ignore[arg-type]
    names = [tool.name for tool in asyncio.run(server.list_tools())]
    assert {"memories.save_memory", "memories.search_memories", "memories.update_memory", "memories.forget_memory"} <= set(names)

    token = current_agent_id.set(7)
    try:
        saved = asyncio.run(server.call_tool("memories.save_memory", {"content": "Flo bevorzugt Fakten."}))
        found = asyncio.run(server.call_tool("memories.search_memories", {"query": "Wie antworten?"}))
        asyncio.run(server.call_tool("memories.update_memory", {"id": 12, "content": "Flo bevorzugt kurze Fakten."}))
        asyncio.run(server.call_tool("memories.update_memory", {"id": 12, "content": "Ohne Kategorie.", "category": None, "tags": []}))
        deleted = asyncio.run(server.call_tool("memories.forget_memory", {"id": 12}))
    finally:
        current_agent_id.reset(token)

    assert service.calls == [
        ("create", 7, "Flo bevorzugt Fakten.", None, None),
        ("search", 7, "Wie antworten?", None, None),
        ("update", 7, 12, "Flo bevorzugt kurze Fakten.", _UNSET, None),
        ("update", 7, 12, "Ohne Kategorie.", None, []),
        ("delete", 7, 12),
    ]
    assert saved.content[0].text
    assert found.content[0].text
    assert deleted.content[0].text


def test_memory_tool_output_schemas_describe_response_fields() -> None:
    server = MCPServer("test")
    register_memory_tools(server, FakeMemoryService())  # type: ignore[arg-type]
    schemas = {tool.name: tool.output_schema for tool in asyncio.run(server.list_tools())}

    assert set(schemas["memories.save_memory"]["properties"]) == {
        "id", "content", "category", "tags", "created_at", "updated_at"
    }
    assert set(schemas["memories.search_memories"]["$defs"]["MemorySearchResult"]["properties"]) == {
        "id", "content", "category", "tags", "created_at", "updated_at", "similarity"
    }
    assert set(schemas["memories.forget_memory"]["properties"]) == {"id", "deleted"}


def test_memory_manage_permission_uses_capability_scope() -> None:
    permission = MemoriesManagePermission()
    allowed = PermissionSet(scope="[]", validity_type="permanent", default_expiry=0)
    denied = PermissionSet(scope=json.dumps(["other"]), validity_type="permanent", default_expiry=0)

    assert permission.allows(allowed, ["manage"])
    assert not permission.allows(denied, ["manage"])
    assert permission.items({}) == ["manage"]


def test_memory_discovery_is_filtered_by_permission_set(monkeypatch) -> None:
    class FakeEngine:
        def dispose(self) -> None:
            pass

    class FakeRepository:
        def __init__(self, _) -> None:
            pass

        def get_permission_set_catalog_ids(self, agent_id: int) -> set[int]:
            assert agent_id == 7
            return {21}

        def get_permission_catalog_id(self, context: str, key: str) -> int | None:
            return 21 if (context, key) == ("memories", "manage") else None

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        tools = asyncio.run(create_mcp_server(
            web_search_service=Mock(), web_content_service=Mock(), memory_service=FakeMemoryService()  # type: ignore[arg-type]
        ).list_tools())
    finally:
        current_agent_id.reset(token)

    assert [tool.name for tool in tools] == [
        "memories.save_memory",
        "memories.search_memories",
        "memories.update_memory",
        "memories.forget_memory",
    ]


def test_memory_discovery_hides_tools_without_memory_permission(monkeypatch) -> None:
    class FakeEngine:
        def dispose(self) -> None:
            pass

    class FakeRepository:
        def __init__(self, _) -> None:
            pass

        def get_permission_set_catalog_ids(self, agent_id: int) -> set[int]:
            assert agent_id == 7
            return set()

        def get_permission_catalog_id(self, context: str, key: str) -> int | None:
            return 21 if (context, key) == ("memories", "manage") else None

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        tools = asyncio.run(create_mcp_server(
            web_search_service=Mock(), web_content_service=Mock(), memory_service=FakeMemoryService()  # type: ignore[arg-type]
        ).list_tools())
    finally:
        current_agent_id.reset(token)

    assert tools == []


@pytest.mark.asyncio
async def test_memory_tools_reject_empty_queries() -> None:
    server = MCPServer("test")
    register_memory_tools(server, FakeMemoryService())  # type: ignore[arg-type]
    token = current_agent_id.set(7)
    try:
        with pytest.raises(ToolError, match="query must not be empty"):
            await server.call_tool("memories.search_memories", {"query": " "})
    finally:
        current_agent_id.reset(token)


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("memories.save_memory", {"content": True}),
        ("memories.save_memory", {"content": "valid", "category": 1}),
        ("memories.save_memory", {"content": "valid", "tags": [1]}),
        ("memories.search_memories", {"query": True}),
        ("memories.search_memories", {"query": "valid", "category": 1}),
        ("memories.search_memories", {"query": "valid", "tags": [1]}),
        ("memories.update_memory", {"id": True, "content": "valid"}),
        ("memories.update_memory", {"id": "12", "content": "valid"}),
        ("memories.update_memory", {"id": 12, "content": True}),
        ("memories.update_memory", {"id": 12, "content": "valid", "category": 1}),
        ("memories.update_memory", {"id": 12, "content": "valid", "tags": [1]}),
        ("memories.forget_memory", {"id": True}),
        ("memories.forget_memory", {"id": "12"}),
    ],
)
def test_memory_tools_reject_invalid_parameter_types_before_service_call(tool_name, arguments) -> None:
    service = FakeMemoryService()
    server = MCPServer("test")
    register_memory_tools(server, service)  # type: ignore[arg-type]
    token = current_agent_id.set(7)
    try:
        with pytest.raises(ToolError, match="validation error"):
            asyncio.run(server.call_tool(tool_name, arguments))
    finally:
        current_agent_id.reset(token)

    assert service.calls == []


def test_memory_tools_pass_valid_optional_metadata_unchanged() -> None:
    service = FakeMemoryService()
    server = MCPServer("test")
    register_memory_tools(server, service)  # type: ignore[arg-type]
    token = current_agent_id.set(7)
    try:
        asyncio.run(
            server.call_tool(
                "memories.save_memory",
                {"content": "Flo bevorzugt Fakten.", "category": "preferences", "tags": ["technical"]},
            )
        )
        asyncio.run(
            server.call_tool(
                "memories.update_memory",
                {"id": 12, "content": "Aktualisiert.", "category": None, "tags": []},
            )
        )
    finally:
        current_agent_id.reset(token)

    assert service.calls == [
        ("create", 7, "Flo bevorzugt Fakten.", "preferences", ["technical"]),
        ("update", 7, 12, "Aktualisiert.", None, []),
    ]


def test_memory_execution_requires_permission_and_valid_grant(monkeypatch) -> None:
    class FakeEngine:
        def dispose(self) -> None:
            pass

    permission_set = PermissionSet(
        id=31,
        agent_id=7,
        permission_catalog_id=21,
        scope="[]",
        validity_type="permanent",
        default_expiry=0,
    )
    valid_grant = PermissionGrant(
        permission_set_id=31,
        valid_from=datetime(2000, 1, 1),
        valid_to=datetime(3000, 1, 1),
        range=None,
    )

    class FakeRepository:
        definition: PermissionSet | None = None
        grants: list[PermissionGrant] = []

        def __init__(self, _) -> None:
            pass

        def get_permission_catalog_id(self, context, key):
            return 21 if (context, key) == ("memories", "manage") else None

        def get_permission_set_by_catalog_id(self, agent_id, catalog_id):
            assert agent_id == 7
            assert catalog_id == 21
            return self.definition

        def get_grants(self, permission_set_id):
            assert permission_set_id == 31
            return self.grants

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    service = FakeMemoryService()
    server = create_mcp_server(
        web_search_service=Mock(), web_content_service=Mock(), memory_service=service  # type: ignore[arg-type]
    )
    agent_token = current_agent_id.set(7)
    non_interactive_token = current_non_interactive.set(True)
    try:
        with pytest.raises(PermissionDenied, match="not grantable"):
            asyncio.run(server.call_tool("memories.save_memory", {"content": "Kein Zugriff."}))

        FakeRepository.definition = permission_set
        with pytest.raises(PermissionDenied, match="no valid grant"):
            asyncio.run(server.call_tool("memories.save_memory", {"content": "Kein Grant."}))

        FakeRepository.grants = [valid_grant]
        asyncio.run(server.call_tool("memories.save_memory", {"content": "Mit Grant."}))
    finally:
        current_non_interactive.reset(non_interactive_token)
        current_agent_id.reset(agent_token)

    assert service.calls == [("create", 7, "Mit Grant.", None, None)]


def test_memory_update_and_forget_use_context_identity_and_preserve_not_found(monkeypatch) -> None:
    class IsolatedMemoryService(FakeMemoryService):
        async def update(self, *args):
            agent_id, memory_id, *_ = args
            self.calls.append(("update", *args))
            if (agent_id, memory_id) != (7, 12):
                raise MemoryNotFoundError(memory_id)
            return MemoryResponse.from_memory(self.memory)

        async def delete(self, *args):
            agent_id, memory_id = args
            self.calls.append(("delete", *args))
            if (agent_id, memory_id) != (7, 12):
                raise MemoryNotFoundError(memory_id)

    class FakeEngine:
        def dispose(self) -> None:
            pass

    permission_set = PermissionSet(
        id=31, agent_id=7, permission_catalog_id=21, scope="[]", validity_type="permanent", default_expiry=0
    )
    grant = PermissionGrant(
        permission_set_id=31, valid_from=datetime(2000, 1, 1), valid_to=datetime(3000, 1, 1), range=None
    )

    class FakeRepository:
        def __init__(self, _) -> None:
            pass

        def get_permission_catalog_id(self, context, key):
            return 21 if (context, key) == ("memories", "manage") else None

        def get_permission_set_by_catalog_id(self, agent_id, catalog_id):
            return permission_set if (agent_id, catalog_id) == (7, 21) else None

        def get_grants(self, permission_set_id):
            assert permission_set_id == 31
            return [grant]

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    service = IsolatedMemoryService()
    server = create_mcp_server(
        web_search_service=Mock(), web_content_service=Mock(), memory_service=service  # type: ignore[arg-type]
    )
    token = current_agent_id.set(7)
    try:
        asyncio.run(server.call_tool("memories.update_memory", {"id": 12, "content": "Eigene Erinnerung."}))
        asyncio.run(server.call_tool("memories.forget_memory", {"id": 12}))
        for memory_id in (13, 14):
            with pytest.raises(ToolError, match="Error executing tool memories.forget_memory"):
                asyncio.run(server.call_tool("memories.forget_memory", {"id": memory_id}))
    finally:
        current_agent_id.reset(token)

    assert service.calls == [
        ("update", 7, 12, "Eigene Erinnerung.", _UNSET, None),
        ("delete", 7, 12),
        ("delete", 7, 13),
        ("delete", 7, 14),
    ]


def test_memory_technical_errors_are_not_successful_results() -> None:
    class FailingMemoryService(FakeMemoryService):
        async def search(self, *args):
            self.calls.append(("search", *args))
            raise ConnectionError("Ollama unavailable")

    service = FailingMemoryService()
    server = MCPServer("test")
    register_memory_tools(server, service)  # type: ignore[arg-type]
    token = current_agent_id.set(7)
    try:
        with pytest.raises(UnexpectedToolError, match="Error executing tool memories.search_memories"):
            asyncio.run(server.call_tool("memories.search_memories", {"query": "Fakten"}))
    finally:
        current_agent_id.reset(token)

    assert service.calls == [("search", 7, "Fakten", None, None)]
