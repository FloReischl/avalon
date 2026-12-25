"""Tavily-backed web search and content extraction."""

import logging

from tavily import TavilyClient

from avalon.backend.secrets_config import get_secrets_config
from avalon.shared.service_models import AiWebContentResponse, AiWebSearchResult


logger = logging.getLogger(__name__)


class TavilyWebService:
    def __init__(self, client: TavilyClient | None = None) -> None:
        self._client = client

    @property
    def _tavily_client(self) -> TavilyClient:
        if self._client is None:
            self._client = TavilyClient(api_key=get_secrets_config().tavily.api_key)
        return self._client

    def search(self, query: str, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None) -> list[AiWebSearchResult]:
        domain_filter = {"include_domains": include_domains, "include_domains_mode": "restrict"} if include_domains else {}
        if exclude_domains:
            domain_filter["exclude_domains"] = exclude_domains
        response = self._tavily_client.search(query=query, topic="general", max_results=max_results, **domain_filter)
        logger.debug("Tavily web search response: %s", response)
        return [
            AiWebSearchResult(
                title=result["title"],
                url=result["url"],
                snippet=result["content"],
                published_date=result.get("published_date"),
                score=result["score"],
            )
            for result in response["results"]
        ]

    def get_content(self, urls: list[str], query: str) -> list[AiWebContentResponse]:
        response = self._tavily_client.extract(
            urls=urls, query=query, chunks_per_source=3, format="markdown"
        )
        logger.debug("Tavily web extract response: %s", response)
        if response.get("failed_results"):
            raise ValueError("Tavily could not extract all requested URLs.")
        results = response["results"]
        if not set(urls).issubset({result["url"] for result in results}):
            raise ValueError("Tavily did not return content for all requested URLs.")
        return [
            AiWebContentResponse(
                url=result["url"],
                content=result["content"] if "content" in result else result["raw_content"],
            )
            for result in results
        ]

    def tavily_search(self, query: str, topic: str = "general", time_range: str | None = None,
                      max_results: int = 10, country: str | None = None,
                      include_domains: list[str] | None = None, exclude_domains: list[str] | None = None) -> list[AiWebSearchResult]:
        response = self._tavily_client.search(
            query=query, topic=topic, time_range=time_range, max_results=max_results, country=country,
            include_domains=include_domains, exclude_domains=exclude_domains,
        )
        logger.debug("Tavily search response: %s", response)
        return [
            AiWebSearchResult(title=result["title"], url=result["url"], snippet=result["content"],
                              published_date=result.get("published_date"), score=result["score"])
            for result in response["results"]
        ]

    def tavily_extract(self, urls: list[str], query: str | None = None) -> list[AiWebContentResponse]:
        arguments = {"urls": urls, "format": "markdown"}
        if query is not None:
            arguments.update(query=query, chunks_per_source=3)
        response = self._tavily_client.extract(**arguments)
        logger.debug("Tavily extract response: %s", response)
        if response.get("failed_results"):
            raise ValueError("Tavily could not extract all requested URLs.")
        results = response["results"]
        if not set(urls).issubset({result["url"] for result in results}):
            raise ValueError("Tavily did not return content for all requested URLs.")
        return [AiWebContentResponse(url=result["url"], content=result["content"] if "content" in result else result["raw_content"]) for result in results]
