import asyncio
from types import SimpleNamespace

import avalon.backend.mcp.client as client_module
from avalon.backend.mcp.client import HttpMcpToolClient
from avalon.backend.services.inference_queue import InferenceTurn, current_inference_turn


def test_mcp_requests_allow_one_hour_for_authorization(monkeypatch):
    observed: dict[str, object] = {}

    class FakeHttpClient:
        def __init__(self, **kwargs):
            observed.update(kwargs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    def fake_transport(url, **__):
        observed["url"] = url
        return object()

    class FakeMcpClient:
        def __init__(self, _):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(client_module.httpx2, "AsyncClient", FakeHttpClient)
    monkeypatch.setattr(client_module, "streamable_http_client", fake_transport)
    monkeypatch.setattr(client_module, "Client", FakeMcpClient)
    monkeypatch.setattr(client_module, "initialize_user_config", lambda: SimpleNamespace(hosting=SimpleNamespace(base_url="http://192.168.1.25:9123")))

    assert asyncio.run(HttpMcpToolClient(2)._request(lambda _: _result())) == "done"
    assert observed["timeout"] == 3600
    assert observed["url"] == "http://192.168.1.25:9123/mcp"


async def _result() -> str:
    return "done"


def test_tool_call_forwards_active_invocation_in_header_and_metadata(monkeypatch):
    observed = {}

    class FakeHttpClient:
        def __init__(self, **kwargs):
            observed["headers"] = kwargs["headers"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    class FakeMcpClient:
        def __init__(self, transport):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def call_tool(self, name, arguments, meta):
            observed["meta"] = meta
            return SimpleNamespace(model_dump=lambda **kwargs: {})

    monkeypatch.setattr(client_module.httpx2, "AsyncClient", FakeHttpClient)
    monkeypatch.setattr(client_module, "streamable_http_client", lambda *args, **kwargs: object())
    monkeypatch.setattr(client_module, "Client", FakeMcpClient)
    monkeypatch.setattr(client_module, "initialize_user_config", lambda: SimpleNamespace(hosting=SimpleNamespace(base_url="http://localhost")))

    async def exercise():
        token = current_inference_turn.set(InferenceTurn("queue-turn"))
        try:
            await HttpMcpToolClient(2, 42).call_tool("web.serp_search", {"keywords": "test"})
        finally:
            current_inference_turn.reset(token)

    asyncio.run(exercise())
    assert observed["headers"]["X-Avalon-Invocation-ID"] == "queue-turn"
    assert observed["meta"]["avalon/execution_context"] == {"chat_id": 42, "invocation_id": "queue-turn"}
