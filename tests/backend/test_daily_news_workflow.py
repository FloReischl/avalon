import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from avalon.shared.service_models import WebSearchResult


@pytest.fixture
def daily_news(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = tmp_path / ".avalon/workflows/daily-news.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("topics: []\n")
    path = Path(__file__).parents[2] / "src/avalon/workflows/daily-news.py"
    spec = importlib.util.spec_from_file_location("daily_news_test", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_search_aggregates_and_deduplicates(daily_news):
    first = WebSearchResult(title="First", url="https://example.test/1", snippet="A")
    second = WebSearchResult(title="Second", url="https://example.test/2", snippet="B")
    search = AsyncMock(side_effect=[[first], [first, second]])
    workflow = SimpleNamespace(mcp=SimpleNamespace(web=SimpleNamespace(serp_search=search)))
    searches = [
        {"query": "AI", "max_results": 5, "region": None},
        {"query": "KI", "max_results": 3, "region": "de-de"},
    ]
    assert asyncio.run(daily_news.web_news_search(workflow, searches)) == [first, second]
    assert search.await_args_list[0].kwargs == {"mode": "news", "timelimit": "d", "max_results": 5, "region": "us-en"}
    assert search.await_args_list[1].kwargs == {"mode": "news", "timelimit": "d", "max_results": 3, "region": "de-de"}


def test_failed_fetch_returns_none_and_logs(daily_news, caplog):
    fetch = AsyncMock(side_effect=RuntimeError("failure"))
    workflow = SimpleNamespace(mcp=SimpleNamespace(web=SimpleNamespace(httpx_fetch=fetch)))
    assert asyncio.run(daily_news.web_news_get_content(workflow, "https://example.test")) is None
    assert "failure" in caplog.text


@pytest.mark.parametrize("has_results", [False, True])
def test_skips_topic_when_no_results_or_fetch_fails(daily_news, monkeypatch, has_results):
    daily_news.TOPICS = [daily_news.Topic("AI", [{"query": "AI", "max_results": 5, "region": None}], 100)]
    result = WebSearchResult(title="A", url="https://example.test", snippet="S")
    monkeypatch.setattr(daily_news, "web_news_search", AsyncMock(return_value=[result] if has_results else []))
    fetch = AsyncMock(return_value=None)
    monkeypatch.setattr(daily_news, "web_news_get_content", fetch)
    llm = AsyncMock(side_effect=['{"title":"A","url":"https://example.test"}', "Welcome"] if has_results else ["Welcome"])
    workflow = SimpleNamespace(llm=llm, add_agent_message=AsyncMock(), get_agent=AsyncMock(return_value=SimpleNamespace(voice="voice")), mcp=SimpleNamespace(content=SimpleNamespace(create_audio=AsyncMock())))
    asyncio.run(daily_news._run(workflow))
    assert fetch.await_count == int(has_results)
    assert workflow.add_agent_message.await_args.args[0].strip() == "Welcome"


def test_ai_search_uses_tavily_news_for_one_day(daily_news):
    from avalon.shared.service_models import AiWebSearchResult

    hit = AiWebSearchResult(title="A", url="https://example.test", snippet="S", published_date=None, score=0.8)
    search = AsyncMock(return_value=[hit])
    workflow = SimpleNamespace(mcp=SimpleNamespace(tavily=SimpleNamespace(search=search)))
    result = asyncio.run(daily_news.web_news_search(workflow, [{"type": "ai", "query": "AI", "max_results": 5}]))
    search.assert_awaited_once_with(query="AI", topic="news", time_range="day", max_results=5)
    assert result == [{"type": "ai", "url": hit.url, "summary": "S", "title": "A"}]


def test_ai_article_uses_tavily_extract(daily_news, monkeypatch):
    daily_news.TOPICS = [daily_news.Topic("AI", [], 100)]
    candidate = {"type": "ai", "title": "A", "url": "https://example.test", "summary": "S"}
    monkeypatch.setattr(daily_news, "web_news_search", AsyncMock(return_value=[candidate]))
    extract = AsyncMock(return_value=[SimpleNamespace(content="Full article")])
    llm = AsyncMock(side_effect=['{"title":"A","url":"https://example.test"}', "Abstract", "Welcome"])
    workflow = SimpleNamespace(llm=llm, add_agent_message=AsyncMock(), get_agent=AsyncMock(return_value=SimpleNamespace(voice="voice")), mcp=SimpleNamespace(tavily=SimpleNamespace(extract=extract), content=SimpleNamespace(create_audio=AsyncMock())))
    asyncio.run(daily_news._run(workflow))
    extract.assert_awaited_once_with(["https://example.test"])
    assert "Full article" in llm.await_args_list[1].args[0]
