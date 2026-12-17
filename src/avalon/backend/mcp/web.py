"""Thin MCP tool registration for web capabilities."""

import json
import logging
from typing import Literal

from mcp.server import MCPServer

from avalon.backend.services.web_search import WebSearchService
from avalon.backend.services.web_content import WebContentService
from avalon.backend.services.tavily_news import TavilyNewsService
from avalon.backend.services.tavily_web import TavilyWebService
from avalon.shared.service_models import (
    AiWebContentResponse,
    AiWebSearchResult,
    NewsContentResponse,
    NewsSearchResult,
    WebContentResponse,
    WebSearchResult,
)


logger = logging.getLogger(__name__)


def register_web_tools(
    mcp: MCPServer, search_service: WebSearchService, content_service: WebContentService,
    tavily_news_service: TavilyNewsService | None = None,
    tavily_web_service: TavilyWebService | None = None,
) -> None:
    """Register web tools that delegate to application services."""
    tavily_news_service = tavily_news_service or TavilyNewsService()
    tavily_web_service = tavily_web_service or TavilyWebService()

    @mcp.tool(name="web.serp_search")
    async def search(
        keywords: str,
        mode: Literal["text", "news"] = "text",
        timelimit: Literal["d", "w", "m"] | None = None,
        unseen: bool = False,
    ) -> list[WebSearchResult]:
        """Search DuckDuckGo for web pages or news articles. Returns titles, URLs, and snippets."""
        logger.info(
            "tool=web.serp_search request=%s",
            json.dumps({"mode": mode, "timelimit": timelimit, "keywords": keywords}, ensure_ascii=False, separators=(",", ":")),
        )
        return await search_service.search(keywords, mode, timelimit, unseen)

    @mcp.tool(name="web.httpx_fetch")
    async def get_content(url: str) -> WebContentResponse:
        """Fetch a web page or plain-text URL and return its extracted text, limited to 20,000 characters."""
        logger.info(
            "tool=web.httpx_fetch request=%s",
            json.dumps({"url": url}, ensure_ascii=False, separators=(",", ":")),
        )
        return await content_service.get_content(url)

    @mcp.tool(name="web.ai_search")
    async def ai_search(query: str, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None) -> list[AiWebSearchResult]:
        """Search the web through Tavily, optionally including or excluding domains."""
        logger.info(
            "tool=web.ai_search request=%s",
            json.dumps({"query": query, "max_results": max_results, **({"include_domains": include_domains} if include_domains else {}), **({"exclude_domains": exclude_domains} if exclude_domains else {})}, ensure_ascii=False, separators=(",", ":")),
        )
        return tavily_web_service.search(query, max_results, include_domains, exclude_domains)

    @mcp.tool(name="web.ai_fetch")
    async def ai_fetch(urls: list[str], query: str) -> list[AiWebContentResponse]:
        """Extract web content as Markdown through Tavily."""
        logger.info(
            "tool=web.ai_fetch request=%s",
            json.dumps({"urls": urls, "query": query}, ensure_ascii=False, separators=(",", ":")),
        )
        return tavily_web_service.get_content(urls, query)

    @mcp.tool(name="news.ai_search")
    async def news_search(
        query: str, days: int = 1, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None
    ) -> list[NewsSearchResult]:
        """Search current news through Tavily, optionally including or excluding domains."""
        logger.info(
            "tool=news.ai_search request=%s",
            json.dumps({"query": query, "days": days, "max_results": max_results, **({"include_domains": include_domains} if include_domains else {}), **({"exclude_domains": exclude_domains} if exclude_domains else {})}, ensure_ascii=False, separators=(",", ":")),
        )
        result = tavily_news_service.news_search(query, days, max_results, include_domains, exclude_domains)
        logger.debug(result)
        return result

    @mcp.tool(name="news.ai_fetch")
    async def news_get_content(urls: list[str], query: str) -> list[NewsContentResponse]:
        """Extract the full content of current-news articles through Tavily."""
        logger.info(
            "tool=news.ai_fetch request=%s",
            json.dumps({"urls": urls, "query": query}, ensure_ascii=False, separators=(",", ":")),
        )
        result = tavily_news_service.news_get_content(urls, query)
        logger.debug(result)
        return result
