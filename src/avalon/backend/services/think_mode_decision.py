"""Decide whether a user turn needs extended reasoning."""

import json
import logging
import time

import httpx

from avalon.backend.config import settings

logger = logging.getLogger(__name__)

INSTRUCTION = """Entscheide, ob die aktuelle Anfrage ausführliches Nachdenken benötigt.
Beurteile die konkrete Schwierigkeit. Vorheriger Kontext dient nur zum Verständnis.
Mehrere Denkschritte, Fehlersuche, Abwägungen oder widersprüchliche Anforderungen
sprechen für true. Einfache Anfragen sprechen für false.
Antworte ausschließlich als JSON-Objekt mit dem booleschen Feld think.

Anfrage: Was ist die Hauptstadt von Frankreich?
Antwort: {"think": false}
Anfrage: Übersetze „Guten Morgen“ ins Englische.
Antwort: {"think": false}
Anfrage: Schreibe ein kurzes Gedicht über das Meer.
Antwort: {"think": false}
Anfrage: Warum schlägt dieser Code fehl? Finde den Fehler und erkläre die Lösung.
Antwort: {"think": true}
Anfrage: Vergleiche zwei Datenbankentwürfe und empfiehl einen anhand der Vorgaben.
Antwort: {"think": true}
Anfrage: Erstelle einen Plan, der diese widersprüchlichen Anforderungen erfüllt.
Antwort: {"think": true}"""

RESPONSE_FORMAT = {
    "type": "object",
    "properties": {"think": {"type": "boolean"}},
    "required": ["think"],
    "additionalProperties": False,
}


def previous_text_turn(messages) -> tuple[str, str] | None:
    """Find the immediately preceding complete user/assistant turn."""
    if len(messages) < 3:
        return None
    previous_user, previous_assistant, current = messages[-3:]

    def field(message, name):
        return message[name] if isinstance(message, dict) else getattr(message, name)

    if [field(item, "role") for item in (previous_user, previous_assistant, current)] != ["user", "assistant", "user"]:
        return None
    return field(previous_user, "content"), field(previous_assistant, "content")


class ThinkModeDecision:
    def __init__(self, models_config):
        self._models_config = models_config

    async def decide(self, prompt: str, previous_turn: tuple[str, str] | None = None) -> bool:
        if len(prompt) > settings.think_mode_long_prompt_chars:
            logger.info("Think mode decision: true (prompt length guardrail)")
            return True

        model = self._models_config.model_by_key(settings.think_mode_decision_model_key)
        context = ""
        if (
            len(prompt) < settings.think_mode_short_prompt_chars
            and previous_turn is not None
            and sum(map(len, previous_turn)) < settings.think_mode_long_prompt_chars
        ):
            context = f"Vorherige Nutzeranfrage:\n{previous_turn[0]}\nVorherige Agent-Antwort:\n{previous_turn[1]}\n\n"

        messages = [
            {"role": "system", "content": INSTRUCTION},
            {"role": "user", "content": f"{context}Aktuelle Anfrage:\n{prompt}"},
        ]
        for attempt in range(1, 4):
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    started = time.perf_counter()
                    try:
                        response = await client.post(
                            f"{model.base_url.rstrip('/')}/api/chat",
                            json={
                                "model": model.model,
                                "messages": messages,
                                "stream": False,
                                "think": False,
                                "format": RESPONSE_FORMAT,
                                "options": {"num_ctx": model.num_ctx},
                                "keep_alive": settings.think_mode_decision_model_keep_alive,
                            },
                        )
                    finally:
                        logger.info("Think mode analysis inference took %.3f s (attempt %s of 3)",
                                    time.perf_counter() - started, attempt)
                    response.raise_for_status()
                result = json.loads(response.json()["message"]["content"])
                if not isinstance(result, dict) or set(result) != {"think"} or type(result["think"]) is not bool:
                    raise ValueError("Think mode response must contain only a boolean think field.")
                logger.info("Think mode decision: %s", str(result["think"]).lower())
                return result["think"]
            except Exception:
                logger.exception("Think mode analysis failed (attempt %s of 3)", attempt)
                if attempt == 3:
                    raise
