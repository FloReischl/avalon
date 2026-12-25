"""Thin MCP tool registration for web capabilities."""

import json
import logging
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context

from avalon.backend.services.web_search import WebSearchService
from avalon.backend.services.web_content import WebContentService
from avalon.backend.services.tavily_news import TavilyNewsService
from avalon.backend.services.tavily_web import TavilyWebService
from avalon.backend.persistence.tool_call_repository import ToolCallRepository, cache_key, normalize_cache_url
from avalon.backend.mcp.security import current_agent_id
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.backend.services.tool_summary import ToolSummaryService
from avalon.backend.services.text_limits import limit_characters
from avalon.backend.config import settings
from avalon.shared.service_models import (
    AiWebContentResponse,
    AiWebSearchResponse,
    AiWebSearchResult,
    NewsContentResponse,
    NewsSearchResult,
    WebContentResponse,
    WebSearchResponse,
    WebSearchResult,
)


logger = logging.getLogger(__name__)


def register_web_tools(
    mcp: MCPServer, search_service: WebSearchService, content_service: WebContentService,
    tavily_news_service: TavilyNewsService | None = None,
    tavily_web_service: TavilyWebService | None = None,
    tool_results: ToolCallRepository | None = None,
    tool_summary: ToolSummaryService | None = None,
) -> None:
    """Register web tools that delegate to application services."""
    tavily_news_service = tavily_news_service or TavilyNewsService()
    tavily_web_service = tavily_web_service or TavilyWebService()

    def associate(ctx: Context, result) -> None:
        if tool_results is None:
            return
        execution = (ctx.request_context.meta or {}).get("avalon/execution_context")
        if (
            isinstance(execution, dict)
            and type(execution.get("chat_id")) is int
            and isinstance(execution.get("invocation_id"), str)
        ):
            turn = current_inference_turn.get()
            invocation_id = turn.invocation_id if turn is not None else execution["invocation_id"]
            tool_results.associate(
                execution["chat_id"], result.id, invocation_id, current_agent_id.get()
            )

    def defer_summary(result) -> None:
        if tool_summary is not None:
            turn = current_inference_turn.get()
            if turn is None:
                raise RuntimeError("Tool summary requires an inference queue turn")
            tool_summary.defer(result, turn)

    @mcp.tool(name="web.serp_search")
    async def search(
        ctx: Context,
        keywords: str,
        mode: Literal["text", "news"] = "text",
        timelimit: Literal["d", "w", "m"] | None = None,
        unseen: bool = False,
        max_results: int = 5,
        region: str = "us-en",
    ) -> WebSearchResponse:
        """Search DuckDuckGo for web pages or news articles. Returns titles, URLs, and snippets."""
        logger.info(
            "tool=web.serp_search request=%s",
            json.dumps({"mode": mode, "timelimit": timelimit, "keywords": keywords}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return WebSearchResponse(result=await search_service.search(keywords, mode, timelimit, unseen, max_results, region))
        criteria = {"keywords": keywords, "mode": mode, "timelimit": timelimit, "unseen": unseen, "max_results": max_results, "region": region}
        if unseen:
            criteria["read_history_revision"] = search_service.unseen_cache_revision()
        key = cache_key("web.serp_search", criteria)
        result = tool_results.find_cached("web.serp_search", key)
        if result is None:
            hits = await search_service.search(keywords, mode, timelimit, unseen, max_results, region)
            result = tool_results.save_search(
                "web.serp_search", key, f"Search results for {keywords}", criteria,
                [hit.model_dump(mode="json") for hit in hits],
            )
        associate(ctx, result)
        hits = tool_results.search_hits(result.id)
        return WebSearchResponse(
            id=result.ext_id, tool=result.tool, query=keywords,
            timestamp=result.created_at.isoformat() + "Z",
            result_ids=[hit.ext_id for hit in hits],
            result=[WebSearchResult.model_validate({**hit.payload, "id": hit.ext_id}) for hit in hits],
        )

    @mcp.tool(name="web.httpx_fetch")
    async def get_content(ctx: Context, url: str) -> WebContentResponse:
        """Fetch a web page or plain-text URL and return its extracted text, limited to 10,000 characters."""
        logger.info(
            "tool=web.httpx_fetch request=%s",
            json.dumps({"url": url}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return await content_service.httpx_fetch(url)
        key = cache_key("web.httpx_fetch", {"url": normalize_cache_url(url)})
        result = tool_results.find_cached("web.httpx_fetch", key)
        created = result is None
        if result is None:
            full, original, extension = await content_service.get_full_content(url)
            result = tool_results.save_fetch(
                "web.httpx_fetch", key, full.url, full.content, original, extension,
                requested_url=url,
            )
        associate(ctx, result)
        if created:
            defer_summary(result)
        content = tool_results.fetch_markdown(result)
        bounded = limit_characters(content, settings.tool_result_max_chars, settings.tool_result_backwalk_fraction)
        return WebContentResponse(
            id=result.ext_id, url=result.url, content=bounded, truncated=len(bounded) < len(content),
            notice=f"Details: fetch_tool_call_result(id='{result.ext_id}')",
        )

    @mcp.tool(name="web.ai_search")
    async def ai_search(ctx: Context, query: str, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None) -> AiWebSearchResponse:
        """Search the web through Tavily, optionally including or excluding domains."""
        logger.info(
            "tool=web.ai_search request=%s",
            json.dumps({"query": query, "max_results": max_results, **({"include_domains": include_domains} if include_domains else {}), **({"exclude_domains": exclude_domains} if exclude_domains else {})}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return AiWebSearchResponse(result=tavily_web_service.search(query, max_results, include_domains, exclude_domains))
        criteria = {
            "query": query, "max_results": max_results,
            "include_domains": include_domains, "exclude_domains": exclude_domains,
        }
        key = cache_key("web.ai_search", criteria)
        result = tool_results.find_cached("web.ai_search", key)
        created = result is None
        if result is None:
            hits = tavily_web_service.search(query, max_results, include_domains, exclude_domains)
            result = tool_results.save_search(
                "web.ai_search", key, f"Search results for {query}", criteria,
                [hit.model_dump(mode="json") for hit in hits],
            )
        associate(ctx, result)
        hits = tool_results.search_hits(result.id)
        if created:
            for hit in hits:
                defer_summary(hit)
        return AiWebSearchResponse(
            id=result.ext_id, tool=result.tool, query=query,
            timestamp=result.created_at.isoformat() + "Z",
            result_ids=[hit.ext_id for hit in hits],
            result=[AiWebSearchResult.model_validate({**hit.payload, "id": hit.ext_id}) for hit in hits],
        )

    @mcp.tool(name="web.ai_fetch")
    async def ai_fetch(ctx: Context, urls: list[str], query: str) -> list[AiWebContentResponse]:
        """Extract web content as Markdown through Tavily."""
        logger.info(
            "tool=web.ai_fetch request=%s",
            json.dumps({"urls": urls, "query": query}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return tavily_web_service.get_content(urls, query)
        results = {}
        missing = {}
        created_ids = set()
        for url in urls:
            key = cache_key("web.ai_fetch", {"url": normalize_cache_url(url), "query": query})
            result = tool_results.find_cached("web.ai_fetch", key)
            if result is None:
                missing.setdefault(key, url)
            else:
                results[key] = result
        if missing:
            for content in tavily_web_service.get_content(list(missing.values()), query):
                key = cache_key("web.ai_fetch", {"url": normalize_cache_url(content.url), "query": query})
                result = tool_results.save_fetch("web.ai_fetch", key, content.url, content.content)
                results[key] = result
                created_ids.add(result.id)
        output = []
        for url in urls:
            key = cache_key("web.ai_fetch", {"url": normalize_cache_url(url), "query": query})
            result = results[key]
            associate(ctx, result)
            if result.id in created_ids:
                defer_summary(result)
                created_ids.remove(result.id)
            content = tool_results.fetch_markdown(result)
            bounded = limit_characters(content, settings.tool_result_max_chars, settings.tool_result_backwalk_fraction)
            output.append(AiWebContentResponse(
                id=result.ext_id, url=result.url, content=bounded, truncated=len(bounded) < len(content),
                notice=f"Details: fetch_tool_call_result(id='{result.ext_id}')",
            ))
        return output

    @mcp.tool(name="tavily.search")
    async def tavily_search(ctx: Context, query: str, topic: Literal["general", "news"] = "general", time_range: Literal["day", "week", "month", "year"] | None = None, max_results: int = 10, country: str | None = None, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None) -> AiWebSearchResponse:
        """Search Tavily for web pages or news articles."""
        logger.info(
            "tool=tavily.search request=%s",
            json.dumps({"query": query, "topic": topic, "time_range": time_range, "max_results": max_results, "country": country, "include_domains": include_domains, "exclude_domains": exclude_domains}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return AiWebSearchResponse(result=tavily_web_service.tavily_search(query, topic, time_range, max_results, country, include_domains, exclude_domains))
        criteria = {
            "query": query, "topic": topic, "time_range": time_range,
            "max_results": max_results, "country": country,
            "include_domains": include_domains, "exclude_domains": exclude_domains,
        }
        key = cache_key("tavily.search", criteria)
        result = tool_results.find_cached("tavily.search", key)
        created = result is None
        if result is None:
            hits = tavily_web_service.tavily_search(query, topic, time_range, max_results, country, include_domains, exclude_domains)
            result = tool_results.save_search(
                "tavily.search", key, f"Search results for {query}", criteria,
                [hit.model_dump(mode="json") for hit in hits],
            )
        associate(ctx, result)
        hits = tool_results.search_hits(result.id)
        if created:
            for hit in hits:
                defer_summary(hit)
        return AiWebSearchResponse(
            id=result.ext_id, tool=result.tool, query=query,
            timestamp=result.created_at.isoformat() + "Z",
            result_ids=[hit.ext_id for hit in hits],
            result=[AiWebSearchResult.model_validate({**hit.payload, "id": hit.ext_id}) for hit in hits],
        )

    @mcp.tool(name="tavily.extract")
    async def tavily_extract(ctx: Context, urls: list[str], query: str | None = None) -> list[AiWebContentResponse]:
        """Extract web content as Markdown through Tavily."""
        logger.info(
            "tool=tavily.extract request=%s",
            json.dumps({"urls": urls, "query": query}, ensure_ascii=False, separators=(",", ":")),
        )
        if tool_results is None:
            return tavily_web_service.tavily_extract(urls, query)
        results = {}
        missing = {}
        created_ids = set()
        for url in urls:
            key = cache_key("tavily.extract", {"url": normalize_cache_url(url), "query": query})
            result = tool_results.find_cached("tavily.extract", key)
            if result is None:
                missing.setdefault(key, url)
            else:
                results[key] = result
        if missing:
            for content in tavily_web_service.tavily_extract(list(missing.values()), query):
                key = cache_key("tavily.extract", {"url": normalize_cache_url(content.url), "query": query})
                result = tool_results.save_fetch("tavily.extract", key, content.url, content.content)
                results[key] = result
                created_ids.add(result.id)
        output = []
        for url in urls:
            key = cache_key("tavily.extract", {"url": normalize_cache_url(url), "query": query})
            result = results[key]
            associate(ctx, result)
            if result.id in created_ids:
                defer_summary(result)
                created_ids.remove(result.id)
            content = tool_results.fetch_markdown(result)
            bounded = limit_characters(content, settings.tool_result_max_chars, settings.tool_result_backwalk_fraction)
            output.append(AiWebContentResponse(
                id=result.ext_id, url=result.url, content=bounded, truncated=len(bounded) < len(content),
                notice=f"Details: fetch_tool_call_result(id='{result.ext_id}')",
            ))
        return output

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
