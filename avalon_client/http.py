"""Shared REST and MCP transport for :class:`AvalonClient`."""

import asyncio
import json as json_module
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client


LOGGER = logging.getLogger(__name__)
TokenProvider = Callable[[], Awaitable[str | None]]


class AvalonHttpClient:
    """Reusable REST and MCP transports sharing one Avalon identity."""

    def __init__(
        self,
        *,
        base_url: str,
        timeout: float = 60.0,
        token_provider: TokenProvider | None = None,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._token_provider = token_provider
        self._default_headers = dict(default_headers or {})
        self._http = httpx.AsyncClient(timeout=timeout)
        self._mcp_http: httpx2.AsyncClient | None = None
        self._mcp_transport: Any = None
        self._mcp_client: Client | None = None
        self._mcp_queue: asyncio.Queue[Any] | None = None
        self._mcp_worker: asyncio.Task[None] | None = None
        self._mcp_ready: asyncio.Future[Client] | None = None
        self._mcp_lock = asyncio.Lock()

    async def _headers(self, headers: dict[str, str] | None, include_auth: bool) -> dict[str, str]:
        request_headers = {**self._default_headers, **(headers or {})}
        if include_auth and self._token_provider is not None and "Authorization" not in request_headers:
            token = await self._token_provider()
            if token is not None:
                request_headers["Authorization"] = f"Bearer {token}"
        return request_headers

    async def request(
        self,
        *,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        content: Any = None,
        data: Any = None,
        json: Any = None,
        files: Any = None,
        timeout: float | None = None,
        stream: bool = False,
        include_auth: bool = True,
    ) -> httpx.Response:
        """Execute one REST request and raise native HTTPX errors unchanged."""
        started = time.monotonic()
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            request = self._http.build_request(
                method, url, headers=await self._headers(headers, include_auth), params=params,
                content=content, data=data, json=json, files=files,
            )
            if timeout is not None:
                request.extensions["timeout"] = httpx.Timeout(timeout).as_dict()
            response = await self._http.send(request, stream=stream)
            response.raise_for_status()
        except (httpx.HTTPError, httpx.RequestError):
            LOGGER.error("REST request failed: %s %s (%.3fs)", method.upper(), path, time.monotonic() - started)
            raise
        LOGGER.debug(
            "REST request succeeded: %s %s (%s, %.3fs)",
            method.upper(), path, response.status_code, time.monotonic() - started,
        )
        return response

    async def request_api(self, *, sub_path: str, method: str, **kwargs: Any) -> httpx.Response:
        """Execute a request relative to Avalon's ``/api/v1`` prefix."""
        return await self.request(method=method, path=f"/api/v1/{sub_path.lstrip('/')}", **kwargs)

    async def request_api_json(
        self, *, sub_path: str, method: str, json: Any = None, **kwargs: Any
    ) -> Any:
        """Execute a REST JSON request and decode the JSON response."""
        response = await self.request_api(sub_path=sub_path, method=method, json=json, **kwargs)
        return response.json()

    async def _get_mcp_client(self, timeout: float | None = None) -> Client:
        """Start the MCP session worker and wait until its session is ready.

        The MCP SDK owns AnyIO task groups, whose context managers must be
        exited in the same task that entered them.  The worker therefore owns
        both the session and all SDK calls for the lifetime of this transport.
        """
        async with self._mcp_lock:
            if self._mcp_worker is None or self._mcp_worker.done():
                self._mcp_queue = asyncio.Queue()
                self._mcp_ready = asyncio.get_running_loop().create_future()
                self._mcp_worker = asyncio.create_task(self._run_mcp_session())
            ready = self._mcp_ready

        assert ready is not None
        if timeout is None:
            timeout = self.timeout
        return await asyncio.wait_for(asyncio.shield(ready), timeout=timeout)

    async def _run_mcp_session(self) -> None:
        ready = self._mcp_ready
        assert ready is not None
        try:
            headers = await self._headers(None, include_auth=True)
            self._mcp_http = httpx2.AsyncClient(headers=headers, timeout=self.timeout)
            self._mcp_transport = streamable_http_client(
                f"{self.base_url}/mcp", http_client=self._mcp_http
            )
            async with self._mcp_transport as streams:
                async with Client(streams, read_timeout_seconds=self.timeout) as client:
                    self._mcp_client = client
                    ready.set_result(client)
                    assert self._mcp_queue is not None
                    while (command := await self._mcp_queue.get()) is not None:
                        operation, args, kwargs, timeout, result = command
                        try:
                            value = await asyncio.wait_for(
                                getattr(client, operation)(*args, **kwargs), timeout=timeout
                            )
                        except BaseException as error:
                            if not result.done():
                                result.set_exception(error)
                        else:
                            if not result.done():
                                result.set_result(value)
        except BaseException as error:
            if not ready.done():
                ready.set_exception(error)
        finally:
            self._mcp_client = None
            self._mcp_transport = None
            if self._mcp_http is not None:
                http, self._mcp_http = self._mcp_http, None
                await http.aclose()

    async def request_mcp(self, operation: str, *args: Any, **kwargs: Any) -> Any:
        """Execute an MCP SDK operation on the reusable Streamable HTTP session."""
        started = time.monotonic()
        try:
            timeout = kwargs.pop("timeout", self.timeout)
            await self._get_mcp_client(timeout)
            if self._mcp_queue is None:
                raise RuntimeError("MCP session is not available")
            response = asyncio.get_running_loop().create_future()
            await self._mcp_queue.put((operation, args, kwargs, timeout, response))
            result = await asyncio.shield(response)
            if getattr(result, "is_error", False):
                raise MCPError(99, f"MCP operation '{operation}' failed: {result.content}")
        except Exception:
            LOGGER.error("MCP operation failed: %s (%.3fs)", operation, time.monotonic() - started)
            raise
        LOGGER.debug("MCP operation succeeded: %s (%.3fs)", operation, time.monotonic() - started)
        return result

    async def request_mcp_json(self, operation: str, *args: Any, **kwargs: Any) -> Any:
        """Execute an MCP operation and return JSON-compatible result data."""
        result = await self.request_mcp(operation, *args, **kwargs)
        structured_content = getattr(result, "structured_content", None)
        if structured_content is not None:
            return structured_content
        if not hasattr(result, "content"):
            model_dump = getattr(result, "model_dump", None)
            if model_dump is not None:
                return model_dump(mode="json")
            return result
        text = "\n".join(
            content.text for content in result.content if getattr(content, "type", None) == "text"
        )
        return json_module.loads(text)

    async def _close_mcp(self) -> None:
        async with self._mcp_lock:
            worker, self._mcp_worker = self._mcp_worker, None
            queue, self._mcp_queue = self._mcp_queue, None
            self._mcp_ready = None
        if worker is not None:
            if not worker.done() and queue is not None:
                await queue.put(None)
            await worker

    async def close(self) -> None:
        """Release REST and MCP transport resources."""
        await self._close_mcp()
        await self._http.aclose()
