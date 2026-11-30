"""Focused contracts for the workflow SDK's AvalonClient integration."""

import asyncio
import ast
import io
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "workflows"))

import avalon_workflows.client as client_module
from avalon_client.api.models import LlmTextResponse
from avalon_client.mcp.models import MailProviderStats
from app.mail.models import BatchCategoryItem as BackendBatchCategoryItem
from app.services.models import NewsSearchResult
from avalon_workflows import AvalonWorkflowClient, ConfirmationCancelled, ConfirmationTable


CONFIRMATION = {
    "schema": {"title": "Review", "columns": [{"key": "title", "type": "str"}]},
    "rows": [{"title": "Original"}],
}
RESULT = [{"title": "Edited", "avalon_confirmation": "approved"}]


def install_avalon(monkeypatch) -> MagicMock:
    avalon = MagicMock()
    avalon.http.request_mcp_json = AsyncMock(return_value={"result": []})
    avalon.close = AsyncMock()
    avalon.api.llm.generate_text = AsyncMock(return_value=LlmTextResponse(content="Text"))
    avalon.api.workflow_executions.request_confirmation = AsyncMock(return_value=RESULT)
    avalon.api.workflow_executions.update_runtime = AsyncMock()
    avalon.api.workflow_executions.create_agent_message = AsyncMock()
    avalon.mcp.mail.get_provider_stats = AsyncMock(return_value=MailProviderStats(all_messages_count=3, inbox_messages_count=2, inbox_unread_count=1, oldest_message_date=None, newest_message_date=None, oldest_inbox_message_date=None))
    avalon.mcp.mail.get_categories = AsyncMock(return_value=["Project"])
    avalon.mcp.mail.set_categories_batch = AsyncMock()
    avalon.mcp.web.news_search = AsyncMock(return_value=[NewsSearchResult(title="News", url="https://example.test", teaser="Text", published_date=None, score=1)])
    monkeypatch.setattr(client_module, "AvalonClient", MagicMock(return_value=avalon))
    return avalon


def workflow_client() -> AvalonWorkflowClient:
    return AvalonWorkflowClient({"avalon": {"backend_url": "http://avalon.test/", "workflow_execution_id": 42, "bearer_token": "parent-agent-token", "model_persona": "Persona", "model_instructions": "Instructions", "current_datetime": "2026-11-09T12:00:00"}})


def test_initializes_central_client_with_runtime_credentials(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()
    client_module.AvalonClient.assert_called_once_with(base_url="http://avalon.test", bearer_token="parent-agent-token", timeout=3600)
    assert client.payload is None
    assert client._avalon is avalon


def test_from_stdin_preserves_runtime_envelope(monkeypatch) -> None:
    install_avalon(monkeypatch)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"avalon":{"backend_url":"http://a","workflow_execution_id":1,"bearer_token":"b"},"payload":[1]}'))
    client = AvalonWorkflowClient.from_stdin()
    assert client.backend_url == "http://a"
    assert client.payload_as_list() == [1]


def test_delegates_generic_and_typed_mcp_calls(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()
    assert asyncio.run(client.call_tool("custom.tool", {"value": 1})) == {"result": []}
    assert asyncio.run(client.get_mail_provider_stats())["all_messages_count"] == 3
    assert asyncio.run(client.get_mail_categories()) == ["Project"]
    result = asyncio.run(client.web_news_search("topic"))
    assert result[0].title == "News"
    assert result[0].url == "https://example.test"
    avalon.http.request_mcp_json.assert_awaited_once_with("call_tool", "custom.tool", {"value": 1}, timeout=3600)
    avalon.mcp.mail.get_provider_stats.assert_awaited_once_with(timeout=3600)
    avalon.mcp.mail.get_categories.assert_awaited_once_with(timeout=3600)
    avalon.mcp.web.news_search.assert_awaited_once_with("topic", 1, 5, timeout=3600)


def test_batch_categories_uses_shared_mail_dto(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()

    asyncio.run(client.set_mail_categories_batch([
        client_module.MailCategoriesBatchItem("first", ["Project"], archive=True),
        {"message_id": "second", "categories": ["Inbox"], "mark_unread": False},
    ]))

    items = avalon.mcp.mail.set_categories_batch.await_args.args[0]
    assert all(isinstance(item, BackendBatchCategoryItem) for item in items)
    assert items == [
        BackendBatchCategoryItem("first", ["Project"], archive=True),
        BackendBatchCategoryItem("second", ["Inbox"], mark_unread=False),
    ]


def test_llm_progress_and_agent_message_delegate_to_api(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()
    assert asyncio.run(client.llm("Prompt")) == "Text"
    asyncio.run(client.progress("Started"))
    asyncio.run(client.add_agent_message("Done"))
    request = avalon.api.llm.generate_text.await_args.args[0]
    assert request.messages[-1].model_dump() == {"role": "user", "content": "Prompt"}
    assert avalon.api.workflow_executions.update_runtime.await_args.kwargs["request"].progress_content == ["Started"]
    assert avalon.api.workflow_executions.create_agent_message.await_args.kwargs["request"].message == "Done"


def test_confirm_preserves_rows_and_cancel_contract(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()
    assert asyncio.run(client.confirm(CONFIRMATION)) == RESULT
    request = avalon.api.workflow_executions.request_confirmation.await_args.kwargs["request"]
    assert request.model_dump(by_alias=True) == CONFIRMATION
    response = httpx.Response(409, json={"detail": "workflow_confirmation_cancelled"}, request=httpx.Request("POST", "http://a"))
    avalon.api.workflow_executions.request_confirmation.side_effect = httpx.HTTPStatusError("cancelled", request=response.request, response=response)
    with pytest.raises(ConfirmationCancelled):
        asyncio.run(client.confirm(CONFIRMATION))


def test_confirm_accepts_confirmation_table_and_propagates_other_errors(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    client = workflow_client()
    table = ConfirmationTable("Review").column("title", str)
    table.rows.add(["Original"])
    assert asyncio.run(client.confirm(table)) == RESULT
    avalon.api.workflow_executions.request_confirmation.side_effect = OSError("connection lost")
    with pytest.raises(OSError, match="connection lost"):
        asyncio.run(client.confirm(CONFIRMATION))


def test_close_releases_central_client_resources(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)
    asyncio.run(workflow_client().close())
    avalon.close.assert_awaited_once()


def test_context_manager_releases_central_client_after_normal_execution(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)

    async def run() -> None:
        async with workflow_client():
            pass

    asyncio.run(run())
    avalon.close.assert_awaited_once()


def test_context_manager_releases_central_client_after_failure(monkeypatch) -> None:
    avalon = install_avalon(monkeypatch)

    async def run() -> None:
        async with workflow_client():
            raise RuntimeError("workflow failed")

    with pytest.raises(RuntimeError, match="workflow failed"):
        asyncio.run(run())
    avalon.close.assert_awaited_once()


@pytest.mark.parametrize(
    ("script_name", "entrypoint"),
    [
        ("create-podcast-list.py", "main"),
        ("news-flash.py", "main"),
        ("gmail-organizer.py", "main"),
        ("gmail-organizer.py", "create_gmail_labels"),
        ("confirmation-test.py", "main"),
    ],
)
def test_workflow_entrypoints_use_client_context_manager(
    script_name: str,
    entrypoint: str,
) -> None:
    script = Path(__file__).parents[2] / "workflows" / script_name
    tree = ast.parse(script.read_text(encoding="utf-8"))
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == entrypoint
    )
    assert isinstance(main.body[0], ast.AsyncWith)
