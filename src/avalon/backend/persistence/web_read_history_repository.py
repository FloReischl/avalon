"""Persistent read history and conservative URL normalization."""

from urllib.parse import unquote_plus, urlsplit, urlunsplit

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session, sessionmaker

from avalon.backend.persistence.models import WebReadHistory


def normalize_url(url: str) -> str:
    """Remove fragments and known tracking parameters without rewriting content keys."""
    parts = urlsplit(url)
    # Preserve userinfo and port exactly; only the hostname is case insensitive.
    userinfo, separator, hostport = parts.netloc.rpartition("@")
    if not separator:
        hostport = parts.netloc
    if hostport.startswith("["):
        end = hostport.find("]") + 1
        hostname, port = hostport[:end], hostport[end:]
    else:
        hostname, colon, port = hostport.partition(":")
        port = colon + port
    netloc = (userinfo + separator if separator else "") + hostname.lower() + port
    parameters = []
    for parameter in parts.query.split("&"):
        key = unquote_plus(parameter.partition("=")[0]).lower()
        if key.startswith("utm_") or key in {"fbclid", "gclid"}:
            continue
        parameters.append(parameter)
    return urlunsplit((parts.scheme.lower(), netloc, parts.path, "&".join(parameters), ""))


class WebReadHistoryRepository:
    """Record and query URLs using the application's session convention."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def mark_read(self, url: str) -> None:
        with self._session_factory() as session:
            session.execute(
                insert(WebReadHistory)
                .values(url=normalize_url(url))
                .on_conflict_do_nothing(index_elements=[WebReadHistory.url])
            )
            session.commit()

    def cache_revision(self) -> int:
        """Change the unseen-search cache key whenever another URL is marked read."""
        with self._session_factory() as session:
            return session.scalar(select(func.count()).select_from(WebReadHistory))

    def is_read(self, url: str) -> bool:
        with self._session_factory() as session:
            return session.scalar(
                select(WebReadHistory.url).where(WebReadHistory.url == normalize_url(url))
            ) is not None
