"""Thin MCP tool registration for web capabilities."""

import json
import logging
from typing import Literal

from mcp.server import MCPServer

from avalon.backend.services.web_search import WebSearchService
from avalon.backend.services.web_content import WebContentService
from avalon.backend.services.tavily_news import TavilyNewsService
from avalon.shared.service_models import (
    NewsContentResponse,
    NewsSearchResult,
    WebContentResponse,
    WebSearchResult,
)


logger = logging.getLogger(__name__)


def register_web_tools(
    mcp: MCPServer, search_service: WebSearchService, content_service: WebContentService,
    tavily_news_service: TavilyNewsService | None = None,
) -> None:
    """Register web tools that delegate to application services."""
    tavily_news_service = tavily_news_service or TavilyNewsService()

    @mcp.tool(name="web.search")
    async def search(
        query: str,
        mode: Literal["text", "news"] = "text",
        timelimit: Literal["d", "w", "m"] | None = None,
        unseen: bool = False,
    ) -> list[WebSearchResult]:
        """Search DuckDuckGo for web pages or news articles. Returns titles, URLs, and snippets."""
        logger.info(
            "tool=web.search request=%s",
            json.dumps({"mode": mode, "timelimit": timelimit, "query": query}, ensure_ascii=False, separators=(",", ":")),
        )
        return await search_service.search(query, mode, timelimit, unseen)

    @mcp.tool(name="web.get_content")
    async def get_content(url: str) -> WebContentResponse:
        """Fetch a web page or plain-text URL and return its extracted text, limited to 20,000 characters."""
        logger.info(
            "tool=web.get_content request=%s",
            json.dumps({"url": url}, ensure_ascii=False, separators=(",", ":")),
        )
        return await content_service.get_content(url)

    @mcp.tool(name="web.news_search")
    async def news_search(
        topic: str, days: int = 1, max_results: int = 10
    ) -> list[NewsSearchResult]:
        """Search current news through Tavily."""
        logger.info(
            "tool=web.news_search request=%s",
            json.dumps({"topic": topic, "days": days, "max_results": max_results}, ensure_ascii=False, separators=(",", ":")),
        )
        result = tavily_news_service.news_search(topic, days, max_results)
        logger.debug(result)
        return result

    @mcp.tool(name="web.news_get_content")
    async def news_get_content(urls: list[str], topic: str) -> list[NewsContentResponse]:
        """Extract the full content of current-news articles through Tavily."""
        logger.info(
            "tool=web.news_get_content request=%s",
            json.dumps({"urls": urls, "topic": topic}, ensure_ascii=False, separators=(",", ":")),
        )
        result = tavily_news_service.news_get_content(urls, topic)
        logger.debug(result)
        return result
