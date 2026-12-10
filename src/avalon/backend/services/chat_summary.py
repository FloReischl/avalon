"""Generate summaries of chat messages using the configured default model."""

import json
import logging
import re
from xml.sax.saxutils import escape

from avalon.backend.models_config import get_models_config
from avalon.backend.runtime.ollama import OllamaRuntime

logger = logging.getLogger(__name__)
TAG_SCHEMA = {"type": "array", "items": {"type": "string"}, "maxItems": 10}


def _message_xml(role: str, content: str) -> str:
    content = content.replace("]]>", "]]]]><![CDATA[>")
    return f"<message><role>{role}</role><content><![CDATA[{content}]]></content></message>"


def _message_parts(role: str, content: str, limit: int) -> list[str]:
    if len(_message_xml(role, content)) <= limit:
        return [_message_xml(role, content)]
    parts = []
    for paragraph in re.split(r"(?<=\n\n)", content):
        if not paragraph:
            continue
        if len(_message_xml(role, paragraph)) <= limit:
            parts.append(_message_xml(role, paragraph))
        else:
            parts.extend(_message_xml(role, sentence) for sentence in re.split(r"(?<=\.)", paragraph) if sentence)
    return parts


def _message_batches(messages, limit: int) -> list[str]:
    batches: list[str] = []
    current = ""
    for message in messages:
        if message.role not in ("user", "assistant"):
            continue
        role = "agent" if message.role == "assistant" else "user"
        for element in _message_parts(role, message.content, limit):
            if current and len(current) + len(element) > limit:
                batches.append(current)
                current = ""
            current += element
    if current:
        batches.append(current)
    return batches


class ChatSummaryService:
    def __init__(self, runtime: OllamaRuntime) -> None:
        self._runtime = runtime

    async def summarize(self, title: str, messages) -> str:
        model = next(model for model in get_models_config().llm_models if model.key == "default")
        batches = _message_batches(messages, model.num_ctx * 2)
        if not batches:
            return ""
        summaries = []
        for batch in batches:
            prompt = (
                "Fasse folgenden Chat Thread zusammen.\n\n"
                "Regeln für deine Zusammenfassung:\n"
                "- Bewerte bei widersprüchlichen Informationen neuere Nachrichten höher als ältere.\n"
                "- Schreibe auf Deutsch, füllwörterfrei und für die Verarbeitung mit LLMs.\n"
                "- Der Chat-Titel dient nur als Kontext und darf nicht Teil der Zusammenfassung sein.\n\n"
                f"<chat><title>{escape(title)}</title><messages>{batch}</messages></chat>"
            )
            summaries.append(await self._generate(prompt, model))
        summary = "\n\n".join(summaries)
        tags_response = await self._generate(
            "Erzeuge für diese Zusammenfassung höchstens zehn deutsche Tags. "
            "Antworte ausschließlich mit einem JSON-Array aus Strings.\n\n" + summary,
            model,
            response_schema=TAG_SCHEMA,
        )
        tags = json.loads(tags_response)
        if not isinstance(tags, list) or len(tags) > 10 or not all(isinstance(tag, str) for tag in tags):
            raise ValueError("Summary tags must be a JSON array of at most ten strings.")
        return f"{summary}\n\nTags: {json.dumps(tags, ensure_ascii=False)}"

    async def _generate(self, prompt, model, *, response_schema=None) -> str:
        options = {"think": False, "model": model}
        if response_schema is not None:
            options["response_schema"] = response_schema
        return "".join([chunk async for chunk in self._runtime.generate_text_stream(
            [{"role": "user", "content": prompt}], **options
        )])


async def summarize_dirty_chats(repository, service: ChatSummaryService) -> None:
    failures = 0
    for chat_id, title in repository.list_dirty_summaries():
        try:
            snapshot = repository.get_summary_snapshot(chat_id)
            if snapshot is None:
                continue
            title, revision, messages = snapshot
            summary = await service.summarize(title, messages)
            repository.store_summary(chat_id, revision, summary)
        except Exception:
            failures += 1
            logger.exception("Chat summary failed for chat %s (%s)", chat_id, title)
            if failures == 5:
                break
    if failures:
        raise RuntimeError(f"Chat summary failed for {failures} chat(s).")
