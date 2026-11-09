from typing import Literal

from ._base import McpClientBase
from .models import NullableStringResponse, StringBoolResponse, StringResponse


class WebClient(McpClientBase):
    async def get_content(self, url: str, *, timeout: float | None = None) -> StringBoolResponse:
        return await self._model(StringBoolResponse, "web.get_content", {"url": url}, timeout=timeout)

    async def news_get_content(self, urls: list[str], topic: str, *, timeout: float | None = None) -> list[StringResponse]:
        result = await self._result("web.news_get_content", {"urls": urls, "topic": topic}, timeout=timeout)
        return [StringResponse.model_validate(item) for item in result]

    async def news_search(self, topic: str, days: int = 1, max_results: int = 10, *, timeout: float | None = None) -> list[NullableStringResponse]:
        result = await self._result("web.news_search", {"topic": topic, "days": days, "max_results": max_results}, timeout=timeout)
        return [NullableStringResponse.model_validate(item) for item in result]

    async def search(self, query: str, mode: Literal["text", "news"] = "text", timelimit: Literal["d", "w", "m"] | None = None, unseen: bool = False, *, timeout: float | None = None) -> list[StringResponse]:
        result = await self._result("web.search", {"query": query, "mode": mode, "timelimit": timelimit, "unseen": unseen}, timeout=timeout)
        return [StringResponse.model_validate(item) for item in result]
