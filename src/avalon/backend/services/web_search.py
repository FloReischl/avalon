"""Application service for DuckDuckGo web search."""

import asyncio
from collections.abc import Callable, Mapping
# import debugpy
import logging
from typing import Any

from ddgs import DDGS
from ddgs.exceptions import DDGSException

from avalon.backend.persistence.web_read_history_repository import WebReadHistoryRepository
from avalon.shared.service_models import WebSearchResult

logger = logging.getLogger(__name__)

SearchProvider = Callable[[str, str, str | None, int, str], list[dict[str, Any]]]


class WebSearchService:
    """Search DuckDuckGo without blocking the application event loop."""

    _TIMEOUT_SECONDS = 10

    def __init__(
        self, provider: SearchProvider | None = None, *, history: WebReadHistoryRepository
    ) -> None:
        self._provider = provider or self._search_duckduckgo
        self._history = history

    def unseen_cache_revision(self) -> int:
        return self._history.cache_revision()

    async def search(
        self, query: str, mode: str = "text", timelimit: str | None = None, unseen: bool = False, max_results: int = 5, region: str = "us-en"
    ) -> list[WebSearchResult]:
        """Return normalized search results or propagate the failure."""
        try:
            raw_results = await asyncio.wait_for(
                asyncio.to_thread(self._provider, query, mode, timelimit, max_results, region),
                timeout=self._TIMEOUT_SECONDS,
            )
        except DDGSException as exc:
            if type(exc) is not DDGSException or str(exc) != "No results found.":
                raise
            logger.warning(
                "DDGS returned no results: query=%r mode=%r timelimit=%r unseen=%r max_results=%r region=%r",
                query, mode, timelimit, unseen, max_results, region,
            )
            return []
        if not isinstance(raw_results, list):
            raise ValueError("DuckDuckGo provider returned an invalid response")

        results = [self._map_result(result, mode) for result in raw_results[:max_results]]
        if unseen:
            results = [result for result in results if not self._history.is_read(result.url)]
        return results

    @classmethod
    def _search_duckduckgo(
        cls, query: str, mode: str, timelimit: str | None, max_results: int, region: str
    ) -> list[dict[str, Any]]:
        ddgs = DDGS(timeout=cls._TIMEOUT_SECONDS)
        # search = ddgs.text if mode == "text" else ddgs.news
        logger.info(f"DDGS: mode: '{mode}' | timelimit: '{timelimit}' | query: '{query}'")

        if mode == "text":
            return ddgs.text(
                query,
                region=region,
                safesearch="off",
                max_results=max_results,
                backend="auto",
                timelimit=timelimit,
            )
        else:
            return ddgs.news(
                query,
                region=region,
                safesearch="off",
                max_results=max_results,
                backend="auto",
                timelimit=timelimit or "d",
            )


    @staticmethod
    def _map_result(result: object, mode: str) -> WebSearchResult:
        if not isinstance(result, Mapping):
            raise ValueError("DuckDuckGo provider returned an invalid result")

        title = result.get("title")
        url = result.get("href" if mode == "text" else "url")
        snippet = result.get("body")
        if not all(isinstance(value, str) for value in (title, url, snippet)):
            raise ValueError("DuckDuckGo provider returned an invalid result")

        mapped = {"title": title, "url": url, "snippet": snippet}
        if mode == "news":
            mapped.update(
                {key: value for key, value in result.items()
                 if key not in {"title", "url", "body"} and isinstance(value, str)}
            )
        return WebSearchResult(**mapped)
