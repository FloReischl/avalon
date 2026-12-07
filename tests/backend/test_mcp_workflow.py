from unittest.mock import Mock
import asyncio
import json
import logging
from types import SimpleNamespace

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context

from avalon.backend.mcp.workflow import register_workflow_tools
from avalon.backend.mcp.security import current_agent_id, current_non_interactive
from avalon.backend.mcp.server import create_mcp_server
from avalon.shared.service_models import WorkflowExecutionResponse
import avalon.backend.mcp.server as mcp_server_module


class FakeWorkflowService:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    async def execute(self, workflow_key: str, payload: object, chat_id: int, invocation_id: str, backend_url: str, agent_id: int | None, **kwargs) -> WorkflowExecutionResponse:
        self.calls.append((workflow_key, payload, chat_id, invocation_id, backend_url, agent_id))
        return WorkflowExecutionResponse(workflow_execution_id=31)


def test_workflow_tool_logs_and_delegates_json_payload(caplog) -> None:
    mcp = MCPServer("Test")
    service = FakeWorkflowService()
    register_workflow_tools(mcp, service)  # type: ignore[arg-type]
    payload = {"values": ["a", 2, False]}

    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.workflow"):
        context = Context(request_context=SimpleNamespace(meta={"avalon/execution_context": {"chat_id": 42, "invocation_id": "turn-1"}}))
        asyncio.run(mcp.call_tool("workflow.execute", {"workflow_key": "test-workflow", "payload": payload}, context))

    assert service.calls[0][:3] == ("test-workflow", payload, 42)
    assert service.calls[0][3] == "turn-1"
    record = next(record for record in caplog.records if "tool=workflow.execute" in record.message)
    assert json.loads(record.message.split("request=", 1)[1]) == {
        "workflow_key": "test-workflow",
        "payload": payload,
    }


def test_workflow_tool_output_schema_describes_execution_id() -> None:
    server = MCPServer("test")
    register_workflow_tools(server, FakeWorkflowService())  # type: ignore[arg-type]
    tool = next(tool for tool in asyncio.run(server.list_tools()) if tool.name == "workflow.execute")

    assert set(tool.output_schema["properties"]) == {"workflow_execution_id"}


def test_non_interactive_workflow_tool_waits_for_completion() -> None:
    class Service(FakeWorkflowService):
        def __init__(self):
            super().__init__()
            self.waited_for = None

        async def wait_for_completion(self, execution_id):
            self.waited_for = execution_id

    mcp = MCPServer("Test")
    service = Service()
    register_workflow_tools(mcp, service)  # type: ignore[arg-type]
    context = Context(request_context=SimpleNamespace(meta={"avalon/execution_context": {"chat_id": 42, "invocation_id": "turn-1"}}))
    token = current_non_interactive.set(True)
    try:
        asyncio.run(mcp.call_tool("workflow.execute", {"workflow_key": "test-workflow", "payload": {}}, context))
    finally:
        current_non_interactive.reset(token)

    assert service.waited_for == 31


def test_workflow_discovery_is_filtered_by_permission_set(monkeypatch) -> None:
    class FakeEngine:
        def dispose(self) -> None:
            pass

    class FakeRepository:
        def __init__(self, _) -> None:
            pass

        def get_permission_set_catalog_ids(self, agent_id: int) -> set[int]:
            assert agent_id == 7
            return {13}

        def get_permission_catalog_id(self, context: str, key: str) -> int | None:
            return 13 if (context, key) == ("workflow", "execute") else None

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())
    token = current_agent_id.set(7)
    try:
        tools = asyncio.run(create_mcp_server(web_search_service=Mock(), web_content_service=Mock(), workflow_service=FakeWorkflowService()).list_tools())  # type: ignore[arg-type]
    finally:
        current_agent_id.reset(token)

    assert [tool.name for tool in tools] == ["workflow.execute"]
