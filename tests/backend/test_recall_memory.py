"""Recall ranking and result construction."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import AsyncMock

import pytest

from avalon.backend.services.recall_memory import RecallMemoryService, _truncate


NOW = datetime(2026, 12, 10, 12)


def chat(chat_id, age=0, summary="Zusammenfassung"):
    return SimpleNamespace(id=chat_id, title=f"Chat {chat_id}", summary=summary,
                           updated_at=NOW - timedelta(days=age))


def message(message_id, role, content):
    return SimpleNamespace(id=message_id, role=role, content=content, created_at=NOW)


@pytest.mark.asyncio
async def test_fusion_boost_and_summary_only():
    repo = Mock()
    repo.search_recall_chats.return_value = [{"chat_id": 1}, {"chat_id": 2}, {"chat_id": 3}]
    repo.search_recall_messages.return_value = [
        {"chat_id": 2, "user_message_id": None, "agent_message_id": 20},
        {"chat_id": 2, "user_message_id": None, "agent_message_id": 21},
    ]
    chats = {1: chat(1, age=1000), 2: chat(2), 3: chat(3, summary="")}
    repo.get_chat.side_effect = chats.get
    repo.get_text_messages.return_value = [message(20, "assistant", "A."), message(21, "assistant", "B.")]
    semantic = Mock(extract=AsyncMock(side_effect=lambda q: q), semantic=AsyncMock(return_value=[]))
    results = await RecallMemoryService(repo, semantic).search("Projekt Solar", 9, 1, datetime(2000, 1, 1), 3, now=NOW)
    assert [r["session_id"] for r in results] == [2, 3, 1]
    assert results[1] == {"session_id": 3, "date": "2026-12-10", "title": "Chat 3", "summary": "", "hits": []}
    assert len(await RecallMemoryService(repo, semantic).search("x", 9, 1, datetime(2000, 1, 1), 1, now=NOW)) == 1


@pytest.mark.asyncio
async def test_windowing_and_three_turn_limit():
    repo = Mock()
    repo.search_recall_chats.return_value = []
    repo.search_recall_messages.return_value = [
        {"chat_id": 1, "user_message_id": 2, "agent_message_id": 3},
        *[{"chat_id": 1, "user_message_id": None, "agent_message_id": n} for n in (4, 5, 6)],
    ]
    repo.get_chat.return_value = chat(1)
    repo.get_text_messages.return_value = [message(1, "user", "Vorlauf."),
        message(2, "user", "Frage."), message(3, "assistant", "Antwort."),
        *[message(n, "assistant", f"Antwort {n}.") for n in (4, 5, 6)]]
    semantic = Mock(extract=AsyncMock(side_effect=lambda q: q), semantic=AsyncMock(return_value=[]))
    result = (await RecallMemoryService(repo, semantic).search("x", 9, 1, datetime(2000, 1, 1), now=NOW))[0]
    assert len(result["hits"]) == 3
    hit = result["hits"][0]
    assert hit["date"] == "2026-12-10"
    assert [m["message_id"] for m in hit["messages"]] == [2, 3]
    assert hit["messages"][0]["preceding_context"] == "Vorlauf."
    assert hit["messages"][1]["preceding_context"] == "Vorlauf.\n\nFrage."


def test_truncation_respects_sentence_boundaries_and_retains_oversized_sentence():
    assert _truncate("Eins. Zwei. Drei.", 11) == "Eins. Zwei."
    assert _truncate("Eins. Zwei. Drei.", 11, tail=True) == "Zwei. Drei."
    oversized = "x" * 3100 + "."
    assert _truncate(oversized + " Danach.", 3000) == oversized
    assert _truncate("Davor. " + oversized, 1500, tail=True) == oversized
