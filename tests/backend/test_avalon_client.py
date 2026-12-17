import asyncio
import logging
from contextlib import asynccontextmanager

import httpx
import pytest

import avalon.client.http as http_module
from avalon.client import AvalonClient
from avalon.client.http import AvalonHttpClient


def run(coroutine):
    return asyncio.run(coroutine)


def test_agent_key_is_required():
    with pytest.raises(TypeError, match="agent_key"):
        AvalonClient()
    with pytest.raises(ValueError, match="agent_key is required"):
        AvalonClient(agent_key=None)
    with pytest.raises(TypeError, match="bearer_token"):
        AvalonClient(agent_key="monique", bearer_token="secret")


def test_explicit_base_url_is_used():
    async def exercise():
        client = AvalonClient(agent_key="monique", base_url="http://example.test/", timeout=12)
        assert client.http.base_url == "http://example.test"
        assert client.http.timeout == 12
        assert client.agent_key == "monique"
        await client.close()

    run(exercise())


def test_agent_token_is_fetched_once_and_reused():
    requests = []

    async def handler(request):
        requests.append(request)
        if request.url.path == "/api/v1/ui/token":
            return httpx.Response(200, json={"agentBearerToken": "token"})
        return httpx.Response(200, json={"ok": True})

    async def exercise():
        client = AvalonClient(agent_key="monique", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        assert await client.http.request_api_json(sub_path="agents", method="get") == {"ok": True}
        assert await client.http.request_api_json(sub_path="agents", method="get") == {"ok": True}
        await client.close()

    run(exercise())
    assert len(requests) == 3
    assert dict(requests[0].url.params) == {"agent_key": "monique"}
    assert requests[1].headers["Authorization"] == "Bearer token"
    assert requests[2].headers["Authorization"] == "Bearer token"


def test_api_json_binary_streaming_and_timeout_override():
    async def handler(request):
        if request.url.path == "/api/v1/json":
            assert request.content == b'{"value":1}'
            return httpx.Response(200, json={"result": True})
        return httpx.Response(200, content=b"binary")

    async def exercise():
        client = AvalonHttpClient(base_url="http://example.test")
        await client._http.aclose()
        client._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        assert await client.request_api_json(sub_path="json", method="post", json={"value": 1}) == {"result": True}
        response = await client.request_api(sub_path="binary", method="get", stream=True, timeout=3)
        assert await response.aread() == b"binary"
        await response.aclose()
        await client.close()

    run(exercise())


def test_http_errors_are_reraised_and_do_not_log_token(caplog):
    async def handler(request):
        if request.url.path == "/api/v1/ui/token":
            return httpx.Response(200, json={"agentBearerToken": "secret-token"})
        return httpx.Response(404, request=request)

    async def exercise():
        client = AvalonClient(agent_key="monique", base_url="http://example.test")
        await client.http._http.aclose()
        client.http._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with pytest.raises(httpx.HTTPStatusError):
            await client.http.request_api(sub_path="nope", method="get")
        await client.close()

    with caplog.at_level(logging.ERROR):
        run(exercise())
    assert "secret-token" not in caplog.text


def test_mcp_path_json_and_resource_cleanup(monkeypatch):
    observed = {}

    class FakeHttp:
        def __init__(self, **kwargs):
            observed["headers"] = kwargs["headers"]

        async def aclose(self):
            observed["closed"] = True

    @asynccontextmanager
    async def fake_transport(url, **_):
        observed["url"] = url
        yield object()

    class Result:
        is_error = False
        content = [type("Text", (), {"type": "text", "text": "{\"ok\": true}"})()]

    class FakeMcp:
        def __init__(self, transport, **__):
            self._transport = transport

        async def __aenter__(self):
            await self._transport.__aenter__()
            return self

        async def __aexit__(self, *_):
            observed["mcp_closed"] = True
            await self._transport.__aexit__(*_)

        async def call_tool(self, name, arguments):
            observed["call"] = (name, arguments)
            return Result()

    monkeypatch.setattr(http_module.httpx2, "AsyncClient", FakeHttp)
    monkeypatch.setattr(http_module, "streamable_http_client", fake_transport)
    monkeypatch.setattr(http_module, "Client", FakeMcp)

    async def exercise():
        async with AvalonClient(agent_key="monique", base_url="http://example.test") as client:
            await client.http._http.aclose()
            client.http._http = httpx.AsyncClient(transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={"agentBearerToken": "secret"})
            ))
            assert await client.http.request_mcp_json("call_tool", "mail", {"limit": 1}) == {"ok": True}

    run(exercise())
    assert observed["url"] == "http://example.test/mcp"
    assert observed["headers"] == {"Authorization": "Bearer secret"}
    assert observed["call"] == ("mail", {"limit": 1})
    assert observed["mcp_closed"] is True
    assert observed["closed"] is True


def test_mcp_session_is_owned_by_worker_task_and_initialized_once(monkeypatch):
    observed = {"created": 0, "entered": [], "exited": []}

    class FakeHttp:
        def __init__(self, **_):
            pass

        async def aclose(self):
            observed["http_closed"] = True

    @asynccontextmanager
    async def fake_transport(*_, **__):
        observed["entered"].append(asyncio.current_task())
        try:
            yield object()
        finally:
            observed["exited"].append(asyncio.current_task())

    class FakeMcp:
        def __init__(self, transport, **__):
            self._transport = transport
            observed["created"] += 1

        async def __aenter__(self):
            await self._transport.__aenter__()
            return self

        async def __aexit__(self, *_):
            observed["mcp_exited"] = asyncio.current_task()
            await self._transport.__aexit__(*_)

        async def ping(self):
            return {"ok": True}

    monkeypatch.setattr(http_module.httpx2, "AsyncClient", FakeHttp)
    monkeypatch.setattr(http_module, "streamable_http_client", fake_transport)
    monkeypatch.setattr(http_module, "Client", FakeMcp)

    async def exercise():
        client = AvalonHttpClient(base_url="http://example.test")
        first, second = await asyncio.gather(
            asyncio.create_task(client.request_mcp("ping")),
            asyncio.create_task(client.request_mcp("ping")),
        )
        assert first == second == {"ok": True}
        await client.close()

    run(exercise())
    assert observed["created"] == 1
    assert observed["entered"] == observed["exited"]
    assert observed["mcp_exited"] == observed["entered"][0]
    assert observed["http_closed"] is True


def test_mcp_json_results_and_timeouts(monkeypatch):
    class FakeHttp:
        def __init__(self, **_):
            pass

        async def aclose(self):
            pass

    @asynccontextmanager
    async def fake_transport(*_, **__):
        yield object()

    class Result:
        is_error = False

        def __init__(self, *, text=None, structured=None, error=False):
            self.content = [] if text is None else [type("Text", (), {"type": "text", "text": text})()]
            self.structured_content = structured
            self.is_error = error

    class ModelResult:
        is_error = False

        def model_dump(self, *, mode):
            assert mode == "json"
            return {"tools": []}

    class FakeMcp:
        def __init__(self, transport, **__):
            self._transport = transport

        async def __aenter__(self):
            await self._transport.__aenter__()
            return self

        async def __aexit__(self, *args):
            await self._transport.__aexit__(*args)

        async def call_tool(self, name):
            if name == "slow":
                await asyncio.sleep(0.05)
            if name == "structured":
                return Result(structured={"answer": True})
            if name == "text":
                return Result(text='{"answer": true}')
            if name == "error":
                return Result(error=True)
            return Result()

        async def list_tools(self):
            return ModelResult()

    monkeypatch.setattr(http_module.httpx2, "AsyncClient", FakeHttp)
    monkeypatch.setattr(http_module, "streamable_http_client", fake_transport)
    monkeypatch.setattr(http_module, "Client", FakeMcp)

    async def exercise():
        client = AvalonHttpClient(base_url="http://example.test", timeout=0.01)
        assert await client.request_mcp_json("call_tool", "structured") == {"answer": True}
        assert await client.request_mcp_json("call_tool", "text") == {"answer": True}
        assert await client.request_mcp_json("list_tools") == {"tools": []}
        with pytest.raises(http_module.MCPError):
            await client.request_mcp("call_tool", "error")
        with pytest.raises(TimeoutError):
            await client.request_mcp("call_tool", "slow")
        assert await client.request_mcp("call_tool", "slow", timeout=0.1)
        await client.close()

    run(exercise())


def test_failed_mcp_initialization_releases_transport(monkeypatch):
    observed = {}

    class FakeHttp:
        def __init__(self, **_):
            pass

        async def aclose(self):
            observed["closed"] = True

    @asynccontextmanager
    async def failing_transport(*_, **__):
        raise RuntimeError("connection failed")
        yield  # pragma: no cover

    monkeypatch.setattr(http_module.httpx2, "AsyncClient", FakeHttp)
    monkeypatch.setattr(http_module, "streamable_http_client", failing_transport)

    async def exercise():
        client = AvalonHttpClient(base_url="http://example.test")
        with pytest.raises(RuntimeError, match="connection failed"):
            await client.request_mcp("ping")
        await client.close()

    run(exercise())
    assert observed["closed"] is True
