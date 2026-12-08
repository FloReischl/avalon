import asyncio
from types import SimpleNamespace

import avalon.backend.mcp.client as client_module
from avalon.backend.mcp.client import HttpMcpToolClient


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
