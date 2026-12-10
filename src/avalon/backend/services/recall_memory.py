"""Rank and assemble historical chat matches for recall."""

import re
from collections import defaultdict
from datetime import datetime, timezone

from avalon.backend.persistence.chat_repository import ChatRepository


# RRF's conventional smoothing constant prevents a single rank from dominating.
_RRF_K = 60
_BOUNDARY = re.compile(r"(?:\n\s*\n|(?<=[.!?])\s+)")


def _truncate(value: str, limit: int, *, tail: bool = False) -> str:
    """Keep whole paragraphs or sentences, including a single oversized sentence."""
    if len(value) <= limit:
        return value
    boundaries = [0, *(match.end() for match in _BOUNDARY.finditer(value)), len(value)]
    if tail:
        eligible = [position for position in boundaries if len(value) - position <= limit and position < len(value)]
        start = min(eligible) if eligible else boundaries[-2]
        return value[start:].strip()
    eligible = [position for position in boundaries if position > 0 and len(value[:position].rstrip()) <= limit]
    end = max(eligible) if eligible else boundaries[1]
    return value[:end].strip()


class RecallMemoryService:
    """Combine independently ranked chat and message matches into recall results."""

    def __init__(self, repository: ChatRepository) -> None:
        self._repository = repository

    def search(
        self, query: str, current_chat_id: int, agent_id: int, since: datetime,
        limit_chats: int = 5, *, now: datetime | None = None,
    ) -> list[dict]:
        now = now or datetime.now(timezone.utc).replace(tzinfo=None)
        chat_hits = self._repository.search_recall_chats(query, current_chat_id, agent_id, since)
        message_hits = self._repository.search_recall_messages(query, current_chat_id, agent_id, since)
        by_chat = defaultdict(list)
        for hit in message_hits:
            by_chat[hit["chat_id"]].append(hit)

        scores = defaultdict(float)
        for rank, hit in enumerate(chat_hits, 1):
            scores[hit["chat_id"]] += 1 / (_RRF_K + rank)
        # Message results are ordered by BM25. Only the best turn ranks each chat.
        for rank, chat_id in enumerate(by_chat, 1):
            scores[chat_id] += 1 / (_RRF_K + rank)

        chats = {chat_id: self._repository.get_chat(chat_id) for chat_id in scores}
        def boosted_score(chat_id: int) -> float:
            age = max(0.0, (now - chats[chat_id].updated_at).total_seconds() / 86400)
            return scores[chat_id] * (1 + 0.1 * 2 ** (-age / 180))

        selected = sorted(scores, key=lambda chat_id: (-boosted_score(chat_id), chat_id))[:limit_chats]
        results = []
        for chat_id in selected:
            chat = chats[chat_id]
            messages = self._repository.get_text_messages(chat_id) if by_chat[chat_id] else []
            positions = {message.id: i for i, message in enumerate(messages)}
            turns = []
            for hit in by_chat[chat_id][:3]:
                matched_messages = []
                for message_id in (hit["user_message_id"], hit["agent_message_id"]):
                    if message_id is None:
                        continue
                    position = positions[message_id]
                    message = messages[position]
                    preceding = "\n\n".join(item.content for item in messages[:position])
                    matched_messages.append({
                        "message_id": message.id,
                        "role": message.role,
                        "date": message.created_at.date().isoformat(),
                        "preceding_context": _truncate(preceding, 1500, tail=True),
                        "content": _truncate(message.content, 3000),
                    })
                turns.append({"date": messages[positions[hit["agent_message_id"]]].created_at.date().isoformat(),
                              "messages": matched_messages})
            results.append({"session_id": chat.id, "date": chat.updated_at.date().isoformat(),
                            "title": chat.title, "summary": chat.summary, "hits": turns})
        return results
