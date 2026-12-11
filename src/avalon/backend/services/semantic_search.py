"""Shared extraction, semantic search and rank fusion for chat search."""

import json
import logging
import time
from collections import defaultdict
from datetime import datetime

import httpx

from avalon.backend.config import settings

logger = logging.getLogger(__name__)


def fuse(*rankings):
    scores = defaultdict(float)
    for ranking in rankings:
        seen = set()
        for item in ranking:
            chat_id = item["chat_id"]
            if chat_id not in seen:
                seen.add(chat_id)
                scores[chat_id] += 1 / (60 + len(seen))
    return scores


class SemanticSearch:
    def __init__(self, models_config, embeddings, repository):
        self._model = models_config.model_by_key(settings.semantic_search_extraction_model_key)
        self._embeddings = embeddings
        self._repository = repository

    async def extract(self, query):
        prompt = ("Extrahiere Kern-Suchbegriffe (für eine deterministische Suche) aus der Anfrage.\n"
                  "- Nur explizit genannte Fakten, nichts erfinden.\n\nAnfrage: " + query)
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    started = time.perf_counter()
                    try:
                        response = await client.post(f"{self._model.base_url.rstrip('/')}/api/chat", json={
                            "model": self._model.model, "messages": [{"role": "user", "content": prompt}],
                            "stream": False, "Think": False, "format": {"type": "array", "items": {"type": "string"}},
                            "options": {"num_ctx": self._model.num_ctx},
                            "keep_alive": settings.semantic_search_extraction_model_keep_alive,
                        })
                    finally:
                        logger.debug("Search term extraction model call took %.3f s (attempt %s)",
                                     time.perf_counter() - started, attempt + 1)
                    response.raise_for_status()
                result = json.loads(response.json()["message"]["content"])
                if not isinstance(result, list) or not all(isinstance(item, str) for item in result):
                    raise ValueError("Extraction response must be an array of strings.")
                return " ".join(result)
            except Exception:
                logger.exception("Search term extraction failed (attempt %s of 3)", attempt + 1)
                if attempt == 2:
                    raise

    async def semantic(self, query, **filters):
        try:
            embedding = await self._embeddings.embed(query, task="query")
            return self._repository.search(embedding, **filters)
        except Exception:
            logger.exception("Semantic chat search failed")
            return []

    async def user_search(self, query, sort, chat_repository):
        if not query.strip():
            return []
        terms = await self.extract(query)
        deterministic = chat_repository.search_chats(terms, "relevance") if terms else []
        hits = await self.semantic(query)
        chat_hits = [hit for hit in hits if hit["document_type"] == "chat"]
        turn_hits = [hit for hit in hits if hit["document_type"] == "turn"]
        scores = fuse(deterministic, chat_hits, turn_hits)
        results = {row["chat_id"]: row for row in deterministic}
        for hit in hits:
            chat_id = hit["chat_id"]
            if chat_id not in results:
                timestamp = hit["last_message_at"]
                results[chat_id] = {"chat_id": chat_id, "title": hit["title"], "snippet": None,
                                    "last_message_at": datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp}
            if not results[chat_id]["snippet"] and hit["document_type"] == "turn":
                snippet = hit["snippet"] or ""
                results[chat_id]["snippet"] = snippet[:160] + ("…" if len(snippet) > 160 else "")
        if sort == "newest":
            return sorted(results.values(), key=lambda r: (r["last_message_at"] is not None, r["last_message_at"] or datetime.min, -r["chat_id"]), reverse=True)[:100]
        return sorted(results.values(), key=lambda r: (-scores[r["chat_id"]], r["chat_id"]))[:100]
