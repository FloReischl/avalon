import asyncio
import pytest
from unittest.mock import Mock

from avalon.shared.service_models import WebSearchResult
from avalon.backend.services.web_search import WebSearchService


def test_default_provider_uses_duckduckgo_with_required_settings(monkeypatch):
    calls: dict[str, object] = {}

    class FakeDDGS:
        def __init__(self, *, timeout: int) -> None:
            calls["timeout"] = timeout

        def text(self, query: str, **kwargs: object) -> list[dict[str, str]]:
            calls["query"] = query
            calls.update(kwargs)
            return []

    monkeypatch.setattr("avalon.backend.services.web_search.DDGS", FakeDDGS)

    assert asyncio.run(WebSearchService(history=Mock()).search("Avalon")) == []
    assert calls == {
        "timeout": 10,
        "query": "Avalon",
        "region": "us-en",
        "safesearch": "off",
        "max_results": 5,
        "backend": "auto",
        "timelimit": None,
    }


def test_search_maps_provider_result():
    service = WebSearchService(
        lambda *_: [
            {
                "title": "Avalon",
                "href": "https://example.test/avalon",
                "body": "Local AI companion",
            }
        ], history=Mock()
    )

    results = asyncio.run(service.search("Avalon local AI"))

    assert results == [
        WebSearchResult(
            title="Avalon",
            url="https://example.test/avalon",
            snippet="Local AI companion",
        )
    ]
    assert [result.model_dump() for result in results] == [
        {
            "title": "Avalon",
            "url": "https://example.test/avalon",
            "snippet": "Local AI companion",
        }
    ]


def test_search_limits_results_and_allows_empty_results():
    provider_results = [
        {"title": str(index), "href": f"https://example.test/{index}", "body": "x"}
        for index in range(6)
    ]

    assert len(asyncio.run(WebSearchService(lambda *_: provider_results, history=Mock()).search("Avalon"))) == 5
    assert asyncio.run(WebSearchService(lambda *_: [], history=Mock()).search("Avalon")) == []


def test_search_propagates_error_without_retry():
    calls = 0

    def broken_provider(_: str, *args) -> list[dict[str, str]]:
        nonlocal calls
        calls += 1
        raise ConnectionError("provider unavailable")

    with pytest.raises(ConnectionError, match="provider unavailable"):
        asyncio.run(WebSearchService(broken_provider, history=Mock()).search("Avalon"))
    assert calls == 1


def test_search_uses_ten_second_timeout(monkeypatch):
    observed_timeout: float | None = None

    async def timeout_immediately(awaitable, *, timeout):
        nonlocal observed_timeout
        observed_timeout = timeout
        await awaitable
        raise asyncio.TimeoutError

    monkeypatch.setattr("avalon.backend.services.web_search.asyncio.wait_for", timeout_immediately)
    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(WebSearchService(lambda *_: [], history=Mock()).search("Avalon"))
    assert observed_timeout == 10


def test_search_rejects_invalid_provider_response():
    with pytest.raises(ValueError, match="invalid result"):
        asyncio.run(WebSearchService(lambda *_: [{"title": "Avalon"}], history=Mock()).search("Avalon"))


@pytest.mark.parametrize("mode", ["text", "news"])
@pytest.mark.parametrize("timelimit", [None, "d", "w", "m"])
def test_mode_and_timelimit_are_forwarded(monkeypatch, mode, timelimit):
    calls = []

    class FakeDDGS:
        def __init__(self, **kwargs):
            pass

        def text(self, query, **kwargs):
            calls.append(("text", query, kwargs))
            return []

        def news(self, query, **kwargs):
            calls.append(("news", query, kwargs))
            return []

    monkeypatch.setattr("avalon.backend.services.web_search.DDGS", FakeDDGS)
    assert asyncio.run(WebSearchService(history=Mock()).search("query", mode, timelimit)) == []
    assert calls[0][0:2] == (mode, "query")
    assert calls[0][2]["timelimit"] == timelimit if not (timelimit == None and mode == "news") else "d"
    assert calls[0][2]["backend"] == "auto"


def test_news_preserves_source_and_date():
    service = WebSearchService(lambda *_: [{"title": "News", "url": "https://example.test", "body": "Body", "source": "Source", "date": "2026-10-21"}], history=Mock())
    results = asyncio.run(service.search("query", "news"))

    assert results == [
        WebSearchResult(
            title="News",
            url="https://example.test",
            snippet="Body",
            source="Source",
            date="2026-10-21",
        )
    ]
    assert [result.model_dump() for result in results] == [
        {"title": "News", "url": "https://example.test", "snippet": "Body", "source": "Source", "date": "2026-10-21"}
    ]


def test_unseen_uses_history_and_propagates_failure():
    class History:
        def is_read(self, url):
            if url.endswith("error"):
                raise RuntimeError("database error")
            return url.endswith("read")

    results = [{"title": url, "href": url, "body": "body"} for url in ["read", "unread", "read"]]
    service = WebSearchService(lambda *_: results, history=History())
    # Use distinct suffixes because both 'read' and 'unread' end in 'read'.
    results[1]["href"] = "new"
    assert [r.url for r in asyncio.run(service.search("q", unseen=True))] == ["new"]
    assert len(asyncio.run(service.search("q"))) == 3
    results[:] = [results[0]]
    assert asyncio.run(service.search("q", unseen=True)) == []
    results[0]["href"] = "error"
    with pytest.raises(RuntimeError, match="database error"):
        asyncio.run(service.search("q", unseen=True))


if __name__ == "__main__":
    pytest.main([__file__, "-k", "test_mode_and_timelimit_are_forwarded", "-v", "-s", "--capture=no" ])


def test_search_forwards_result_limit_and_region(monkeypatch):
    calls = []

    class FakeDDGS:
        def __init__(self, **kwargs):
            pass

        def news(self, query, **kwargs):
            calls.append(kwargs)
            return [{"title": str(i), "url": f"https://example.test/{i}", "body": "S"} for i in range(5)]

    monkeypatch.setattr("avalon.backend.services.web_search.DDGS", FakeDDGS)
    results = asyncio.run(WebSearchService(history=Mock()).search("query", mode="news", max_results=3, region="de-de"))
    assert len(results) == 3
    assert calls[0]["max_results"] == 3
    assert calls[0]["region"] == "de-de"


def test_no_results_exception_returns_empty_and_logs_parameters(caplog):
    from ddgs.exceptions import DDGSException

    def no_results(*args):
        raise DDGSException("No results found.")

    service = WebSearchService(no_results, history=Mock())
    assert asyncio.run(service.search("Politik Bayern", "news", "d", True, 8, "de-de")) == []
    assert "Politik Bayern" in caplog.text
    for expected in ("news", "timelimit='d'", "unseen=True", "max_results=8", "de-de"):
        assert expected in caplog.text
    assert caplog.records[-1].levelname == "WARNING"


def test_other_ddgs_errors_propagate():
    from ddgs.exceptions import DDGSException

    def failure(*args):
        raise DDGSException("upstream failure")

    with pytest.raises(DDGSException, match="upstream failure"):
        asyncio.run(WebSearchService(failure, history=Mock()).search("query"))


def test_news_result_content_is_not_logged(monkeypatch, caplog):
    import logging

    class FakeDDGS:
        def __init__(self, **kwargs):
            pass

        def news(self, query, **kwargs):
            return [{"title": "title", "url": "https://example.test", "body": "unique-secret-snippet"}]

    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr("avalon.backend.services.web_search.DDGS", FakeDDGS)
    assert len(asyncio.run(WebSearchService(history=Mock()).search("query", mode="news"))) == 1
    assert "unique-secret-snippet" not in caplog.text
