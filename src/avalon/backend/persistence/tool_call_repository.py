"""Storage primitives for web tool results and their chat associations."""

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote_plus
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.persistence.models import Chat, ChatToolCallResult, ToolCallResult, ToolSearchHit

logger = logging.getLogger(__name__)

_TRACKING_PARAMETERS = {
    "gclid", "dclid", "gbraid", "wbraid", "utm_id", "utm_source", "utm_medium",
    "utm_campaign", "utm_source_platform", "utm_term", "utm_content",
}
_PREFIXES = {
    "web.serp_search": "serp", "web.ai_search": "ai_src",
    "web.httpx_fetch": "httpx", "web.ai_fetch": "ai_ft",
    "tavily.search": "tavily_src", "tavily.extract": "tavily_ext",
}


def normalize_cache_url(url: str) -> str:
    """Remove only the agreed tracking parameters without rewriting the URL."""
    main, fragment_separator, fragment = url.partition("#")
    base, query_separator, query = main.partition("?")
    if not query_separator:
        return url
    parameters = query.split("&")
    remaining = [part for part in parameters if unquote_plus(part.partition("=")[0]) not in _TRACKING_PARAMETERS]
    if len(remaining) == len(parameters):
        return url
    result = base + ("?" + "&".join(remaining) if remaining else "")
    return result + (fragment_separator + fragment if fragment_separator else "")


def cache_key(tool: str, criteria: dict[str, object]) -> str:
    """Identify a tool call without discarding result-affecting arguments."""
    return json.dumps({"tool": tool, "criteria": criteria}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class ToolCallRepository:
    def __init__(self, session_factory: sessionmaker[Session], storage_dir: Path | None = None) -> None:
        self._session_factory = session_factory
        self._storage_dir = storage_dir or Path.home() / ".avalon" / "storage" / "tool_calls"

    @staticmethod
    def _new_id(tool: str, *, hit: bool = False) -> str:
        prefix = _PREFIXES[tool] + ("_res" if hit else "")
        return f"{prefix}_{uuid4().hex}"

    def find_cached(self, tool: str, key: str, *, now: datetime | None = None) -> ToolCallResult | None:
        now = now or datetime.now(timezone.utc).replace(tzinfo=None)
        query = select(ToolCallResult).where(ToolCallResult.tool == tool, ToolCallResult.cache_key == key)
        if tool in {"web.serp_search", "web.ai_search", "tavily.search"}:
            query = query.where(ToolCallResult.created_at > now - timedelta(hours=12))
        with self._session_factory() as session:
            result = session.scalar(query.order_by(ToolCallResult.created_at.desc(), ToolCallResult.id.desc()).limit(1))
        if result is None:
            logger.debug("Tool result cache miss for %s", tool)
        else:
            logger.info("Tool result cache hit for %s: %s", tool, result.ext_id)
        return result

    def save_fetch(self, tool: str, key: str, url: str, markdown: str, original: str | None = None,
                   original_extension: str | None = None, requested_url: str | None = None) -> ToolCallResult:
        ext_id = self._new_id(tool)
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        markdown_path = self._storage_dir / f"{ext_id}.md"
        original_path = self._storage_dir / f"{ext_id}.{original_extension}" if original is not None and original_extension else None
        written: list[Path] = []
        try:
            if original_path is not None:
                written.append(original_path)
                original_path.write_text(original, encoding="utf-8")
            written.append(markdown_path)
            markdown_path.write_text(markdown, encoding="utf-8")
            with self._session_factory() as session:
                result = ToolCallResult(
                    ext_id=ext_id, tool=tool, kind="fetch", cache_key=key,
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None), url=url,
                    length=len(markdown), content_file=str(original_path or markdown_path),
                    markdown_file=str(markdown_path), payload={"requested_url": requested_url or url},
                )
                session.add(result)
                session.commit()
            if tool == "web.httpx_fetch":
                logger.info("Stored tool result %s for %s: files=%s", ext_id, tool, [str(path) for path in written])
            else:
                logger.info("Stored tool result %s for %s", ext_id, tool)
            return result
        except Exception:
            for path in written:
                path.unlink(missing_ok=True)
            raise

    def save_search(self, tool: str, key: str, title: str, criteria: dict, hits: list[dict]) -> ToolCallResult:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        written: list[Path] = []
        try:
            with self._session_factory() as session:
                result = ToolCallResult(ext_id=self._new_id(tool), tool=tool, kind="search", cache_key=key,
                                        created_at=now, title=title, payload=criteria)
                session.add(result)
                session.flush()
                self._storage_dir.mkdir(parents=True, exist_ok=True)
                original_path = self._storage_dir / f"{result.ext_id}.txt"
                markdown_path = self._storage_dir / f"{result.ext_id}.md"
                written.append(original_path)
                original_path.write_text(json.dumps({"criteria": criteria, "results": hits}, ensure_ascii=False), encoding="utf-8")
                markdown = "\n\n".join(
                    [f"# {title}"] + [f"{rank}. [{hit['title']}]({hit['url']})\n\n{hit['snippet']}"
                                      for rank, hit in enumerate(hits, 1)]
                )
                written.append(markdown_path)
                markdown_path.write_text(markdown, encoding="utf-8")
                result.content_file = str(original_path)
                result.markdown_file = str(markdown_path)
                result.length = len(markdown)
                for rank, hit in enumerate(hits, 1):
                    child = ToolCallResult(ext_id=self._new_id(tool, hit=True), tool=tool, kind="search_hit",
                                           created_at=now, title=hit["title"], url=hit["url"], payload=hit)
                    path = self._storage_dir / f"{child.ext_id}.md"
                    written.append(path)
                    path.write_text(hit["snippet"], encoding="utf-8")
                    child.content_file = child.markdown_file = str(path)
                    child.length = len(hit["snippet"])
                    session.add(child)
                    session.flush()
                    session.add(ToolSearchHit(search_id=result.id, result_id=child.id, rank=rank, snippet=hit["snippet"]))
                session.commit()
        except Exception:
            for path in written:
                path.unlink(missing_ok=True)
            raise
        if tool == "web.serp_search":
            logger.info("Stored search %s with %s results: files=%s", result.ext_id, len(hits), [str(path) for path in written])
        else:
            logger.info("Stored search %s with %s results", result.ext_id, len(hits))
        return result

    def search_hits(self, search_id: int) -> list[ToolCallResult]:
        with self._session_factory() as session:
            return list(session.scalars(
                select(ToolCallResult).join(ToolSearchHit, ToolSearchHit.result_id == ToolCallResult.id)
                .where(ToolSearchHit.search_id == search_id).order_by(ToolSearchHit.rank)
            ))

    def fetch_markdown(self, result: ToolCallResult) -> str:
        if result.markdown_file is None:
            raise RuntimeError(f"Tool result {result.ext_id} has no Markdown file")
        return Path(result.markdown_file).read_text(encoding="utf-8")

    def get_result(self, result_id: int) -> ToolCallResult:
        with self._session_factory() as session:
            result = session.get(ToolCallResult, result_id)
            if result is None:
                raise LookupError(f"Tool result {result_id} does not exist")
            return result

    def get_by_external_id(self, ext_id: str) -> ToolCallResult | None:
        with self._session_factory() as session:
            return session.scalar(select(ToolCallResult).where(ToolCallResult.ext_id == ext_id))

    def chat_results(self, chat_id: int) -> list[tuple[ChatToolCallResult, ToolCallResult]]:
        with self._session_factory() as session:
            return list(session.execute(
                select(ChatToolCallResult, ToolCallResult)
                .join(ToolCallResult, ToolCallResult.id == ChatToolCallResult.result_id)
                .where(ChatToolCallResult.chat_id == chat_id)
                .order_by(ChatToolCallResult.id)
            ).all())

    def save_summary_and_lead(self, result_id: int, summary: str, lead: str) -> None:
        result = self.get_result(result_id)
        if result.markdown_file is None:
            raise RuntimeError(f"Tool result {result.ext_id} has no Markdown file")
        path = Path(result.markdown_file)
        summary_path = path.with_name(f"{path.stem} - summary.md")
        lead_path = path.with_name(f"{path.stem} - lead.md")
        written = []
        try:
            written.append(summary_path)
            summary_path.write_text(summary, encoding="utf-8")
            written.append(lead_path)
            lead_path.write_text(lead, encoding="utf-8")
            with self._session_factory() as session:
                stored = session.get(ToolCallResult, result_id)
                if stored is None:
                    raise LookupError(f"Tool result {result_id} does not exist")
                stored.summary_file = str(summary_path)
                stored.lead_file = str(lead_path)
                session.commit()
        except Exception:
            for written_path in written:
                written_path.unlink(missing_ok=True)
            raise
        if result.tool in {"web.serp_search", "web.httpx_fetch"}:
            logger.info("Stored summary and lead for tool result %s: files=%s", result.ext_id, [str(path) for path in written])
        else:
            logger.info("Stored summary and lead for tool result %s", result.ext_id)

    def associate(self, chat_id: int, result_id: int, invocation_id: str, agent_id: int | None = None) -> None:
        with self._session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None or (agent_id is not None and chat.agent_id != agent_id):
                raise PermissionDenied("Tool result context does not belong to the agent's chat.")
            turn_seq = session.scalar(
                select(ChatToolCallResult.turn_seq).where(
                    ChatToolCallResult.chat_id == chat_id,
                    ChatToolCallResult.invocation_id == invocation_id,
                ).limit(1)
            )
            if turn_seq is None:
                turn_seq = chat.next_message_seq - 1
            session.add(ChatToolCallResult(
                chat_id=chat_id, result_id=result_id, invocation_id=invocation_id, turn_seq=turn_seq,
            ))
            session.commit()
