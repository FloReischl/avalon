from typing import Literal

from app.services.models import NewsContentResponse, NewsSearchResult, WebContentResponse, WebSearchResult

from ._base import McpClientBase


class WebClient(McpClientBase):
    async def get_content(self, url: str, *, timeout: float | None = None) -> WebContentResponse:
        return await self._model(WebContentResponse, "web.get_content", {"url": url}, timeout=timeout)

    async def news_get_content(self, urls: list[str], topic: str, *, timeout: float | None = None) -> list[NewsContentResponse]:
        return await self._models(NewsContentResponse, "web.news_get_content", {"urls": urls, "topic": topic}, timeout=timeout)

    async def news_search(self, topic: str, days: int = 1, max_results: int = 10, *, timeout: float | None = None) -> list[NewsSearchResult]:
        return await self._models(NewsSearchResult, "web.news_search", {"topic": topic, "days": days, "max_results": max_results}, timeout=timeout)

    async def search(self, query: str, mode: Literal["text", "news"] = "text", timelimit: Literal["d", "w", "m"] | None = None, unseen: bool = False, *, timeout: float | None = None) -> list[WebSearchResult]:
        return await self._models(WebSearchResult, "web.search", {"query": query, "mode": mode, "timelimit": timelimit, "unseen": unseen}, timeout=timeout)
