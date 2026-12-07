"""Shared helpers for typed Avalon REST API namespaces."""

from collections.abc import AsyncIterator
from typing import Any, TypeVar

from pydantic import BaseModel

from avalon_client.http import AvalonHttpClient

ModelT = TypeVar("ModelT", bound=BaseModel)


class ApiClientBase:
    def __init__(self, http: AvalonHttpClient) -> None:
        self._http = http

    @staticmethod
    def _body(value: BaseModel | None) -> dict[str, Any] | None:
        return None if value is None else value.model_dump(mode="json", by_alias=True, exclude_unset=True)

    async def _model(self, model: type[ModelT], *, method: str, path: str, timeout: float | None = None,
                     params: dict[str, Any] | None = None, body: BaseModel | None = None) -> ModelT:
        payload = await self._http.request_api_json(
            sub_path=path, method=method, params=params, json=self._body(body), timeout=timeout
        )
        return model.model_validate(payload)

    async def _models(self, model: type[ModelT], *, method: str, path: str, timeout: float | None = None,
                      params: dict[str, Any] | None = None) -> list[ModelT]:
        payload = await self._http.request_api_json(sub_path=path, method=method, params=params, timeout=timeout)
        return [model.model_validate(item) for item in payload]

    async def _json(self, *, method: str, path: str, timeout: float | None = None,
                    params: dict[str, Any] | None = None, body: BaseModel | None = None) -> Any:
        return await self._http.request_api_json(
            sub_path=path, method=method, params=params, json=self._body(body), timeout=timeout
        )

    async def _empty(self, *, method: str, path: str, timeout: float | None = None,
                     body: BaseModel | None = None) -> None:
        response = await self._http.request_api(
            sub_path=path, method=method, json=self._body(body), timeout=timeout
        )
        await response.aclose()

    async def _bytes(self, *, path: str, timeout: float | None = None) -> bytes:
        response = await self._http.request_api(sub_path=path, method="get", timeout=timeout)
        try:
            return response.content
        finally:
            await response.aclose()

    async def _bytes_post(self, *, path: str, body: BaseModel, timeout: float | None = None) -> bytes:
        response = await self._http.request_api(sub_path=path, method="post", json=self._body(body), timeout=timeout)
        try:
            return response.content
        finally:
            await response.aclose()

    async def _upload(self, *, path: str, file: bytes, filename: str, content_type: str | None,
                      timeout: float | None = None) -> Any:
        files = {"file": (filename, file, content_type)}
        response = await self._http.request_api(sub_path=path, method="post", files=files, timeout=timeout)
        try:
            return response.json()
        finally:
            await response.aclose()

    async def _stream(self, *, path: str, params: dict[str, Any] | None = None,
                      timeout: float | None = None) -> AsyncIterator[bytes]:
        response = await self._http.request_api(
            sub_path=path, method="get", params=params, timeout=timeout, stream=True
        )
        try:
            async for chunk in response.aiter_bytes():
                yield chunk
        finally:
            await response.aclose()

    async def _stream_post(self, *, path: str, body: BaseModel,
                           timeout: float | None = None) -> AsyncIterator[bytes]:
        response = await self._http.request_api(
            sub_path=path, method="post", json=self._body(body), timeout=timeout, stream=True
        )
        try:
            async for chunk in response.aiter_bytes():
                yield chunk
        finally:
            await response.aclose()
