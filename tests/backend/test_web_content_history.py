import asyncio

import pytest
from mcp.server import MCPServer
from sqlalchemy import select

from app.mcp.web import register_web_tools
from app.persistence.database import create_database_engine, create_session_factory
from app.persistence.migrations import run_migrations
from app.persistence.models import WebReadHistory
from app.persistence.web_read_history_repository import WebReadHistoryRepository
from app.services.web_content import WebContentService
from app.services.web_search import WebSearchService


@pytest.fixture
def history(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    yield WebReadHistoryRepository(factory), factory
    engine.dispose()


def call_tool(history, url):
    mcp = MCPServer("Test")
    register_web_tools(mcp, WebSearchService(), WebContentService(history))
    return asyncio.run(mcp.call_tool("web.get-content", {"url": url}))


def test_direct_read_is_persistent_idempotent_and_preserves_response(history, httpx_mock):
    repo, factory = history
    url = "https://example.test/redirect?utm_source=test"
    for _ in range(2):
        httpx_mock.add_response(url=url, status_code=302, headers={"location": "/article"})
        httpx_mock.add_response(url="https://example.test/article", headers={"content-type": "text/plain"}, text="Hello")
    first_result = call_tool(repo, url)
    with factory() as session:
        first = session.scalar(select(WebReadHistory))
        read_at = first.read_at
    assert repo.is_read("https://example.test/redirect")
    assert not repo.is_read("https://example.test/article")
    assert call_tool(repo, url) == first_result
    assert first_result.structured_content == {"url": "https://example.test/article", "content": "Hello", "truncated": False}
    with factory() as session:
        rows = session.scalars(select(WebReadHistory)).all()
        assert len(rows) == 1
        assert rows[0].read_at == read_at


@pytest.mark.parametrize("failure", ["http", "extraction"])
def test_failed_fetch_does_not_mark_read(history, httpx_mock, failure, monkeypatch):
    repo, _ = history
    url = "https://example.test/article"
    if failure == "http":
        httpx_mock.add_response(url=url, status_code=500)
    else:
        httpx_mock.add_response(url=url, headers={"content-type": "text/html"}, text="<html></html>")
        monkeypatch.setattr("app.services.web_content.trafilatura.extract", lambda *args, **kwargs: None)
    with pytest.raises(Exception, match="Error executing tool web.get-content"):
        call_tool(repo, url)
    assert not repo.is_read(url)


def test_history_write_failure_fails_tool(history, httpx_mock, monkeypatch):
    repo, _ = history
    url = "https://example.test/article"
    httpx_mock.add_response(url=url, headers={"content-type": "text/plain"}, text="Hello")
    def fail(url):
        raise RuntimeError("write failed")
    monkeypatch.setattr(repo, "mark_read", fail)
    with pytest.raises(Exception, match="Error executing tool web.get-content"):
        call_tool(repo, url)
    assert not repo.is_read(url)
