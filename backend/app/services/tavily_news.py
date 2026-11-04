"""Tavily-backed services for current news."""

from tavily import TavilyClient

from app.secrets_config import get_secrets_config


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
        self, topic: str, days: int = 1, max_results: int = 10
    ) -> list[dict[str, str|None]]:
        """Search current news and retain only relevant Tavily results."""
        response = self._tavily_client.search(
            query=topic,
            topic="news",
            days=days,
            max_results=max_results,
            search_depth="basic"
        )
        results = response["results"]
        return [
            {
                "title": result["title"],
                "url": result["url"],
                "teaser": result["content"],
                "published_date": result["published_date"],
            }
            for result in results
            if result["score"] > 0.5
        ]

    def news_get_content(self, urls: list[str], topic: str) -> list[dict[str, str]]:
        """Extract every requested article or fail the complete request."""
        response = self._tavily_client.extract(
            urls=urls,
            query=topic,
            chunks_per_source=3,
            extract_depth="basic"
        )
        if response.get("failed_results"):
            raise ValueError("Tavily could not extract all requested URLs.")

        results = response["results"]
        extracted_urls = {result["url"] for result in results}
        if not set(urls).issubset(extracted_urls):
            raise ValueError("Tavily did not return content for all requested URLs.")
        return [{"url": result["url"], "content": result["raw_content"]} for result in results]
