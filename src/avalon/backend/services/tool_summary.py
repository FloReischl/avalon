"""Deferred, bounded summaries of persisted web tool results."""

import json
import logging

from avalon.backend.config import settings
from avalon.backend.persistence.models import ToolCallResult
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.runtime.base import ModelRuntime
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.services.inference_queue import InferenceTurn
from avalon.backend.services.markdown_chunker import MarkdownChunker
from avalon.backend.services.text_limits import count_words, limit_characters, limit_words
from avalon.backend.state import get_avalon_state

logger = logging.getLogger(__name__)

_STRING_LIST_SCHEMA: dict[str, object] = {"type": "array", "items": {"type": "string"}}


class ToolSummaryService:
    def __init__(self, repository: ToolCallRepository) -> None:
        self._repository = repository
        self._chunker = MarkdownChunker(settings.tool_summary_chunk_tokens)

    def defer(self, result: ToolCallResult, turn: InferenceTurn) -> None:
        """Capture the originating runtime before the main call finishes."""
        if turn.runtime is None:
            state = get_avalon_state()
            model = state.current_llm
            turn.runtime = OllamaRuntime(
                model=model, think_support=state.think_support, use_model_think_default=False,
            )
            turn.think_mode = model.think_mode if state.think_support else None
        runtime = turn.runtime
        think_mode = turn.think_mode
        turn.defer(lambda: self.process(result.id, runtime, think_mode))
        logger.info("Queued summary for tool result %s", result.ext_id)

    async def process(self, result_id: int, runtime: ModelRuntime, think_mode: bool | None) -> None:
        result = self._repository.get_result(result_id)
        content = self._repository.fetch_markdown(result)
        summary = ""
        for chunk in self._chunker.chunk(content):
            prompt = [
                {"role": "system", "content": (
                    "Ergänze die bisherige Zusammenfassung um neue Informationen aus dem aktuellen "
                    "Abschnitt. Antworte ausschließlich als JSON-Liste von Strings mit neuen, "
                    "redundanzfreien Stichpunkten ohne Aufzählungszeichen."
                )},
                {"role": "user", "content": f"Bisherige Zusammenfassung:\n{summary}\n\nAktueller Abschnitt:\n{chunk}"},
            ]
            points = await self._generate(runtime, prompt, think_mode, "summary", result.ext_id)
            if points is None:
                summary = limit_words(content, 1000, settings.tool_result_backwalk_fraction)
                break
            addition = "\n".join(f"- {point.strip()}" for point in points)
            if addition:
                summary = f"{summary}\n{addition}" if summary else addition
            if len(summary) >= settings.tool_summary_max_chars:
                summary = limit_characters(summary, settings.tool_summary_max_chars, settings.tool_result_backwalk_fraction)
                break

        if count_words(summary) <= 100:
            lead = summary
        else:
            prompt = [
                {"role": "system", "content": (
                    "Erzeuge aus der Zusammenfassung einen Lead mit höchstens 100 Wörtern. "
                    "Antworte ausschließlich als JSON-Liste von Strings."
                )},
                {"role": "user", "content": summary},
            ]
            parts = await self._generate(runtime, prompt, think_mode, "lead", result.ext_id, max_words=100)
            lead = ("\n".join(parts) if parts is not None
                    else limit_words(summary, 100, settings.tool_result_backwalk_fraction))
        self._repository.save_summary_and_lead(result.id, summary, lead)

    @staticmethod
    async def _generate(
        runtime: ModelRuntime, prompt: list[dict[str, str]], think_mode: bool | None,
        stage: str, result_id: str, *, max_words: int | None = None,
    ) -> list[str] | None:
        for attempt in range(1, 4):
            try:
                response = await runtime.generate_text_messages(
                    prompt, think_mode=think_mode, output_json_schema=_STRING_LIST_SCHEMA,
                )
                parts = json.loads(response)
                if not isinstance(parts, list) or not all(isinstance(part, str) for part in parts):
                    raise ValueError("Expected a JSON list of strings")
                if max_words is not None and count_words(" ".join(parts)) > max_words:
                    raise ValueError(f"Lead exceeds {max_words} words")
                return parts
            except Exception as exc:
                if attempt < 3:
                    logger.warning("Tool %s attempt %s failed for %s: %s", stage, attempt, result_id, exc)
                else:
                    logger.exception("Tool %s failed after three attempts for %s", stage, result_id)
        return None
