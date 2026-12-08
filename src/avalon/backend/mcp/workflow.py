"""Thin MCP tool registration for registered workflow execution."""

import json
import logging

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from pydantic import JsonValue

from avalon.backend.user_config import initialize_user_config
from avalon.backend.mcp.security import current_agent_id, current_non_interactive
from avalon.backend.services.workflows import WorkflowService
from avalon.shared.service_models import WorkflowExecutionResponse


logger = logging.getLogger(__name__)


def register_workflow_tools(mcp: MCPServer, service: WorkflowService) -> None:
    """Register workflow tools that delegate to the workflow application service."""

    @mcp.tool(name="workflow.execute")
    async def execute(
        workflow_key: str, payload: JsonValue, ctx: Context
    ) -> WorkflowExecutionResponse:
        """Execute one registered workflow with a JSON payload."""
        logger.info(
            "tool=workflow.execute request=%s",
            json.dumps(
                {"workflow_key": workflow_key, "payload": payload},
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        )
        meta = ctx.request_context.meta or {}
        execution_context = meta.get("avalon/execution_context")
        if (
            not isinstance(execution_context, dict)
            or not isinstance(execution_context.get("chat_id"), int)
            or not isinstance(execution_context.get("invocation_id"), str)
        ):
            raise ValueError("workflow.execute requires Avalon execution context.")
        non_interactive = current_non_interactive.get()
        response = await service.execute(
            workflow_key,
            payload,
            execution_context["chat_id"],
            execution_context["invocation_id"],
            initialize_user_config().hosting.base_url,
            current_agent_id.get(),
            **({"non_interactive": True} if non_interactive else {}),
        )
        if non_interactive:
            await service.wait_for_completion(response.workflow_execution_id)
        return response
