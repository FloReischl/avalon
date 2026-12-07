"""Tests for persistent URL read history."""

import sqlite3

import pytest
from sqlalchemy import select

from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import WebReadHistory
from avalon.backend.persistence.web_read_history_repository import WebReadHistoryRepository, normalize_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("HTTPS://Example.COM/News?utm_source=x&id=1&fbclid=y&gclid=z#section", "https://example.com/News?id=1"),
        ("https://Example.com/a?x=a%20b&x=2&UTM_medium=z", "https://example.com/a?x=a%20b&x=2"),
        ("http://User:Pass@[2001:DB8::1]:8080/a?keep=1", "http://User:Pass@[2001:db8::1]:8080/a?keep=1"),
    ],
)
def test_normalize_url(url, expected):
    assert normalize_url(url) == expected


def test_history_migration_idempotence_and_persistence(tmp_path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    factory = create_session_factory(engine)
    repo = WebReadHistoryRepository(factory)
    assert not repo.is_read("https://example.com/article?id=1")
    repo.mark_read("https://EXAMPLE.com/article?id=1&utm_source=test")
    with factory() as session:
        first = session.scalar(select(WebReadHistory))
        read_at = first.read_at
    repo.mark_read("https://example.com/article?id=1&fbclid=123#top")
    with factory() as session:
        rows = session.scalars(select(WebReadHistory)).all()
        assert len(rows) == 1
        assert rows[0].read_at == read_at
    engine.dispose()

    another_engine = create_database_engine(path)
    try:
        reopened = WebReadHistoryRepository(create_session_factory(another_engine))
        assert reopened.is_read("https://example.com/article?id=1&gclid=456")
        assert not reopened.is_read("https://example.com/article?id=2")
        with sqlite3.connect(path) as connection:
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO web_read_history (url) VALUES (?)", ("https://example.com/article?id=1",))
    finally:
        another_engine.dispose()
