"""Tavily-backed services for current news."""

import logging

from tavily import TavilyClient

from avalon.backend.secrets_config import get_secrets_config
from avalon.shared.service_models import NewsContentResponse, NewsSearchResult


logger = logging.getLogger(__name__)


class TavilyNewsService:
    """Access Tavily news search and article extraction."""

    def __init__(self, client: TavilyClient | None = None) -> None:
        self._client = client

    @property
    def _tavily_client(self) -> TavilyClient:
        if self._client is None:
            self._client = TavilyClient(api_key=get_secrets_config().tavily.api_key)
        return self._client

    def news_search(
        self, query: str, days: int = 1, max_results: int = 10, include_domains: list[str] | None = None, exclude_domains: list[str] | None = None
    ) -> list[NewsSearchResult]:
        """Search current news and retain only relevant Tavily results."""
        domain_filter = {"include_domains": include_domains, "include_domains_mode": "prefer"} if include_domains else {}
        if exclude_domains:
            domain_filter["exclude_domains"] = exclude_domains
        response = self._tavily_client.search(
            query=query,
            topic="news",
            days=days,
            max_results=max_results,
            **domain_filter,
        )
        logger.debug("Tavily news search response: %s", response)
        return [
            NewsSearchResult(
                title=result["title"],
                url=result["url"],
                snippet=result["content"],
                published_date=result.get("published_date"),
                score=result["score"],
            )
            for result in response["results"]
            # if result["score"] > 0.5
        ]

    def news_get_content(self, urls: list[str], query: str) -> list[NewsContentResponse]:
        """Extract every requested article or fail the complete request."""
        response = self._tavily_client.extract(
            urls=urls,
            query=query,
            chunks_per_source=3,
        )
        logger.debug("Tavily news extract response: %s", response)
        if response.get("failed_results"):
            raise ValueError("Tavily could not extract all requested URLs.")

        def _get_content(res: dict):
            return res["content"] if "content" in res else res["raw_content"]

        results = response["results"]
        extracted_urls = {result["url"] for result in results}
        if not set(urls).issubset(extracted_urls):
            raise ValueError("Tavily did not return content for all requested URLs.")
        
        return [
            NewsContentResponse(url=result["url"], content=_get_content(result))
            for result in results
        ]
