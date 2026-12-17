from ._base import McpClientBase
from .models import NewsContentResponse, NewsSearchResult


class NewsClient(McpClientBase):
    async def ai_search(self, query: str, days: int = 1, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None, *, timeout: float | None = None) -> list[NewsSearchResult]:
        arguments = {"query": query, "days": days, "max_results": max_results}
        if include_domains:
            arguments["include_domains"] = include_domains
        if exclude_domains:
            arguments["exclude_domains"] = exclude_domains
        return await self._models(NewsSearchResult, "news.ai_search", arguments, timeout=timeout)

    async def ai_fetch(self, urls: list[str], query: str, *, timeout: float | None = None) -> list[NewsContentResponse]:
        return await self._models(NewsContentResponse, "news.ai_fetch", {"urls": urls, "query": query}, timeout=timeout)
