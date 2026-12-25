from typing import Literal

from ._base import McpClientBase
from .models import AiWebContentResponse, AiWebSearchResult


class TavilyClient(McpClientBase):
    async def search(
        self, query: str, topic: Literal["general", "news"] = "general",
        time_range: Literal["day", "week", "month", "year"] | None = None,
        max_results: int = 10, country: str | None = None,
        include_domains: list[str] | None = None, exclude_domains: list[str] | None = None,
        *, timeout: float | None = None,
    ) -> list[AiWebSearchResult]:
        return await self._models(AiWebSearchResult, "tavily.search", {
            "query": query, "topic": topic, "time_range": time_range,
            "max_results": max_results, "country": country,
            "include_domains": include_domains, "exclude_domains": exclude_domains,
        }, timeout=timeout)

    async def extract(
        self, urls: list[str], query: str | None = None, *, timeout: float | None = None,
    ) -> list[AiWebContentResponse]:
        return await self._models(AiWebContentResponse, "tavily.extract", {
            "urls": urls, "query": query,
        }, timeout=timeout)
