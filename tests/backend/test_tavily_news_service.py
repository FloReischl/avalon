import pytest

from avalon.shared.service_models import NewsContentResponse, NewsSearchResult
from avalon.backend.services.tavily_news import TavilyNewsService


class FakeTavilyClient:
    def __init__(self, *, search_response=None, extract_response=None, error=None):
        self.search_response = search_response
        self.extract_response = extract_response
        self.error = error
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(("search", kwargs))
        if self.error:
            raise self.error
        return self.search_response

    def extract(self, **kwargs):
        self.calls.append(("extract", kwargs))
        if self.error:
            raise self.error
        return self.extract_response


def test_news_search_forwards_defaults_and_maps_results():
    client = FakeTavilyClient(search_response={"results": [
        {"title": "Keep", "url": "https://keep", "content": "Teaser", "published_date": "2026-11-01", "score": 0.6},
        {"title": "Threshold", "url": "https://threshold", "content": "No", "published_date": "2026-11-01", "score": 0.5},
        {"title": "Low", "url": "https://low", "content": "No", "published_date": "2026-11-01", "score": 0.4},
    ]})

    results = TavilyNewsService(client).news_search("Avalon")

    assert results == [
        NewsSearchResult(title="Keep", url="https://keep", snippet="Teaser", published_date="2026-11-01", score=0.6),
        NewsSearchResult(title="Threshold", url="https://threshold", snippet="No", published_date="2026-11-01", score=0.5),
        NewsSearchResult(title="Low", url="https://low", snippet="No", published_date="2026-11-01", score=0.4),
    ]
    assert [result.model_dump() for result in results] == [
        {"title": "Keep", "url": "https://keep", "snippet": "Teaser", "published_date": "2026-11-01", "score": 0.6},
        {"title": "Threshold", "url": "https://threshold", "snippet": "No", "published_date": "2026-11-01", "score": 0.5},
        {"title": "Low", "url": "https://low", "snippet": "No", "published_date": "2026-11-01", "score": 0.4},
    ]
    assert client.calls == [("search", {"query": "Avalon", "topic": "news", "days": 1, "max_results": 10})]


def test_news_search_without_published_date():
    client = FakeTavilyClient(search_response={"results": [
        {"title": "News", "url": "https://example.com", "content": "Teaser", "score": 0.9},
    ]})

    results = TavilyNewsService(client).news_search("Avalon")

    assert results[0].published_date is None


def test_news_search_allows_empty_results_and_propagates_tavily_errors():
    assert TavilyNewsService(FakeTavilyClient(search_response={"results": []})).news_search("Avalon") == []
    with pytest.raises(ConnectionError, match="unavailable"):
        TavilyNewsService(FakeTavilyClient(error=ConnectionError("unavailable"))).news_search("Avalon")


def test_news_get_content_forwards_parameters_and_maps_results():
    client = FakeTavilyClient(extract_response={"results": [
        {"url": "https://one", "content": "One"}, {"url": "https://two", "content": "Two"}
    ], "failed_results": []})

    results = TavilyNewsService(client).news_get_content(["https://one", "https://two"], "climate")

    assert results == [
        NewsContentResponse(url="https://one", content="One"),
        NewsContentResponse(url="https://two", content="Two"),
    ]
    assert [result.model_dump() for result in results] == [
        {"url": "https://one", "content": "One"}, {"url": "https://two", "content": "Two"}
    ]
    assert client.calls == [("extract", {"urls": ["https://one", "https://two"], "query": "climate", "chunks_per_source": 3})]


@pytest.mark.parametrize("response", [
    {"results": [{"url": "https://one", "content": "One"}], "failed_results": [{"url": "https://two"}]},
    {"results": [{"url": "https://one", "content": "One"}], "failed_results": []},
])
def test_news_get_content_rejects_partial_extractions(response):
    with pytest.raises(ValueError, match="all requested URLs"):
        TavilyNewsService(FakeTavilyClient(extract_response=response)).news_get_content(
            ["https://one", "https://two"], "topic"
        )


def test_news_get_content_propagates_tavily_errors():
    with pytest.raises(ConnectionError, match="unavailable"):
        TavilyNewsService(FakeTavilyClient(error=ConnectionError("unavailable"))).news_get_content(["https://one"], "topic")


@pytest.mark.parametrize("domains", [None, []])
def test_news_search_without_domains_does_not_restrict(domains):
    client = FakeTavilyClient(search_response={"results": []})
    TavilyNewsService(client).news_search("Avalon", include_domains=domains, exclude_domains=domains)
    assert client.calls == [("search", {"query": "Avalon", "topic": "news", "days": 1, "max_results": 10})]


@pytest.mark.asyncio
async def test_news_mcp_forwards_domains_to_tavily():
    from mcp.server import MCPServer
    from avalon.backend.mcp.web import register_web_tools

    client = FakeTavilyClient(search_response={"results": []})
    server = MCPServer("test")
    register_web_tools(server, object(), object(), tavily_news_service=TavilyNewsService(client))
    await server.call_tool("news.ai_search", {"query": "Avalon", "include_domains": ["example.com"], "exclude_domains": ["blocked.example"]})
    assert client.calls == [("search", {
        "query": "Avalon", "topic": "news", "days": 1, "max_results": 10,
        "include_domains": ["example.com"], "include_domains_mode": "prefer", "exclude_domains": ["blocked.example"],
    })]


def test_news_search_excludes_without_including_domains():
    client = FakeTavilyClient(search_response={"results": []})
    TavilyNewsService(client).news_search("Avalon", exclude_domains=["blocked.example"])
    assert client.calls == [("search", {"query": "Avalon", "topic": "news", "days": 1, "max_results": 10, "exclude_domains": ["blocked.example"]})]
