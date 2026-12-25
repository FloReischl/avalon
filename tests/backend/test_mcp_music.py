from unittest.mock import Mock
import asyncio
import json
import logging
from types import SimpleNamespace

from httpx import ASGITransport, AsyncClient
from mcp.server import MCPServer


import avalon.backend.main as main_module
from avalon.backend.mcp.security import bearer_token_for_agent
from avalon.backend.mcp.music import register_music_tools
from avalon.backend.mcp.server import create_mcp_server


class FakeMusicService:
    def __init__(self) -> None:
        self.track_ids: list[int] | None = None

    def play_tracks(self, track_ids: list[int]) -> None:
        self.track_ids = track_ids


def test_mcp_server_exposes_music_and_web_tools():
    mcp = create_mcp_server(FakeMusicService(), web_search_service=Mock(), web_content_service=Mock())  # type: ignore[arg-type]

    tools = asyncio.run(mcp.list_tools())

    assert [tool.name for tool in tools] == [
        "music.play_tracks",
        "web.serp_search",
        "web.httpx_fetch",
        "web.ai_search",
        "web.ai_fetch",
        "tavily.search",
        "tavily.extract",
        "workflow.execute",
        "content.create-audio",
        "file.copy",
        "mail.set_provider",
        "mail.get_provider_stats",
        "mail.get_messages",
        "mail.get_messages_by_thread",
        "mail.get_mail",
        "mail.get_attachment",
        "mail.get_categories",
        "mail.create_categories",
        "mail.set_categories",
        "mail.set_categories_batch",
        "mail.unset_categories",
    ]


def test_music_tool_logs_request_and_delegates_to_service(caplog):
    mcp = MCPServer("Test")
    service = FakeMusicService()
    register_music_tools(mcp, service)  # type: ignore[arg-type]

    with caplog.at_level(logging.INFO, logger="avalon.backend.mcp.music"):
        asyncio.run(mcp.call_tool("music.play_tracks", {"track_ids": [2, 999, 1]}))

    assert service.track_ids == [2, 999, 1]
    log_record = next(
        record for record in caplog.records
        if "tool=music.play_tracks" in record.getMessage()
    )
    assert json.loads(log_record.getMessage().split("request=", 1)[1]) == {
        "track_ids": [2, 999, 1],
    }


def test_mcp_is_available_at_backend_mcp_path(monkeypatch):
    monkeypatch.setattr(main_module, "initialize_secrets_config", lambda: object())
    monkeypatch.setattr(
        main_module,
        "initialize_user_config",
        lambda: SimpleNamespace(chat=SimpleNamespace(agent_key="default"), hosting=SimpleNamespace(host="avalon.test")),
    )
    monkeypatch.setattr(
        main_module,
        "initialize_agents_config",
        lambda: SimpleNamespace(agents=[]),
    )
    monkeypatch.setattr(main_module, "load_agents_config", lambda: SimpleNamespace(agents=[]))
    monkeypatch.setattr(main_module, "initialize_workflows_config", lambda: object())
    state = SimpleNamespace(current_llm=object(), think_support=False)
    monkeypatch.setattr(main_module, "initialize_avalon_state", lambda *_: state)

    async def get_think_support(self, model):
        assert model is state.current_llm
        return True

    monkeypatch.setattr(main_module.OllamaRuntime, "get_think_support", get_think_support)
    monkeypatch.setattr(main_module, "run_migrations", lambda: None)
    monkeypatch.setattr(
        main_module,
        "AuthorizationRepository",
        lambda _: SimpleNamespace(
            reconcile_chat_permissions=lambda _: None,
            reconcile_agents_permissions=lambda _: None,
        ),
    )
    monkeypatch.setattr(
        main_module,
        "ChatRepository",
        lambda _: SimpleNamespace(get_agent_by_key=lambda _: SimpleNamespace(id=1)),
    )
    monkeypatch.setattr(
        main_module,
        "ScheduledTaskRepository",
        lambda _: SimpleNamespace(ensure_summary_task=lambda _: None, ensure_embedding_task=lambda _: None),
    )
    async def stop_scheduler():
        pass

    monkeypatch.setattr(
        main_module,
        "ScheduledTaskScheduler",
        lambda *_, **__: SimpleNamespace(start=lambda: None, stop=stop_scheduler),
    )

    async def request_mcp():
        application = main_module.create_app()
        async with application.router.lifespan_context(application):
            transport = ASGITransport(app=application)
            async with AsyncClient(
                transport=transport,
                base_url="http://avalon.test:8095",
                follow_redirects=True,
            ) as client:
                return await client.post(
                    "/mcp",
                    headers={
                        "Accept": "application/json, text/event-stream",
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {bearer_token_for_agent(1)}",
                    },
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2025-11-25",
                            "capabilities": {},
                            "clientInfo": {"name": "test", "version": "1"},
                        },
                    },
                )

    response = asyncio.run(request_mcp())
    assert state.think_support is True

    assert response.status_code == 200
    assert '"name":"Avalon Backend"' in response.text


def test_mcp_rejects_missing_bearer_token(monkeypatch):
    monkeypatch.setattr(main_module, "initialize_user_config", lambda: SimpleNamespace(hosting=SimpleNamespace(host="avalon.test")))

    async def request_mcp():
        application = main_module.create_app()
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://avalon.test:8095") as client:
            return await client.post("/mcp", json={})

    response = asyncio.run(request_mcp())

    assert response.status_code == 401
    assert response.json() == {"detail": "Bearer token required."}
