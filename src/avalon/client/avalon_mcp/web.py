from typing import Literal

from .models import AiWebContentResponse, AiWebSearchResult, WebContentResponse, WebSearchResult

from ._base import McpClientBase


class WebClient(McpClientBase):
    async def httpx_fetch(self, url: str, *, timeout: float | None = None) -> WebContentResponse:
        return await self._model(WebContentResponse, "web.httpx_fetch", {"url": url}, timeout=timeout)

    async def serp_search(self, keywords: str, mode: Literal["text", "news"] = "text", timelimit: Literal["d", "w", "m"] | None = None, unseen: bool = False, max_results: int = 5, region: str = "us-en", *, timeout: float | None = None) -> list[WebSearchResult]:
        return await self._models(WebSearchResult, "web.serp_search", {"keywords": keywords, "mode": mode, "timelimit": timelimit, "unseen": unseen, "max_results": max_results, "region": region}, timeout=timeout)

    async def ai_search(self, query: str, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None, *, timeout: float | None = None) -> list[AiWebSearchResult]:
        arguments = {"query": query, "max_results": max_results}
        if include_domains:
            arguments["include_domains"] = include_domains
        if exclude_domains:
            arguments["exclude_domains"] = exclude_domains
        return await self._models(AiWebSearchResult, "web.ai_search", arguments, timeout=timeout)

    async def ai_fetch(self, urls: list[str], query: str, *, timeout: float | None = None) -> list[AiWebContentResponse]:
        return await self._models(AiWebContentResponse, "web.ai_fetch", {"urls": urls, "query": query}, timeout=timeout)
