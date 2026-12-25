"""Render persisted tool results according to their age within a chat."""

import json
import logging
from pathlib import Path
from xml.etree import ElementTree as ET

from avalon.backend.config import settings
from avalon.backend.persistence.models import Message, TextMessage
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.text_limits import limit_characters

logger = logging.getLogger(__name__)


def build_tool_result_context(
    repository: ToolCallRepository, chat_id: int, messages: list[Message],
) -> str:
    max_seq = max((message.seq for message in messages), default=0)
    user_turns = [message.seq for message in messages if isinstance(message, TextMessage) and message.role == "user"]
    latest = {}
    for association, result in repository.chat_results(chat_id):
        if association.turn_seq <= max_seq:
            latest[result.id] = (association, result)
    if not latest:
        return ""

    logger.debug("Building tool-result context for chat %s with %s results", chat_id, len(latest))

    root = ET.Element("tool_call_results")
    for association, result in sorted(latest.values(), key=lambda item: item[0].id):
        age = sum(seq > association.turn_seq for seq in user_turns)
        element = ET.SubElement(root, result.tool.removeprefix("web."))
        ET.SubElement(element, "id").text = result.ext_id
        if result.kind == "fetch":
            if age <= 2:
                ET.SubElement(element, "url").text = result.url
                ET.SubElement(element, "content").text = limit_characters(
                    repository.fetch_markdown(result), settings.tool_result_max_chars,
                    settings.tool_result_backwalk_fraction,
                )
            else:
                if result.lead_file is None:
                    raise RuntimeError(f"Tool result {result.ext_id} has no lead")
                ET.SubElement(element, "lead").text = Path(result.lead_file).read_text(encoding="utf-8")
        elif result.tool == "web.serp_search":
            ET.SubElement(element, "query").text = result.payload["keywords"]
            for hit in repository.search_hits(result.id):
                child = ET.SubElement(element, "result")
                ET.SubElement(child, "id").text = hit.ext_id
                if age <= 2:
                    ET.SubElement(child, "data").text = json.dumps(hit.payload, ensure_ascii=False)
        elif result.tool in {"web.ai_search", "tavily.search"}:
            if age == 0:
                ET.SubElement(element, "query").text = result.payload["query"]
            for hit in repository.search_hits(result.id):
                child = ET.SubElement(element, "result")
                ET.SubElement(child, "id").text = hit.ext_id
                if age == 0:
                    ET.SubElement(child, "data").text = json.dumps(hit.payload, ensure_ascii=False)
                else:
                    if hit.lead_file is None:
                        raise RuntimeError(f"Tool result {hit.ext_id} has no lead")
                    ET.SubElement(child, "lead").text = Path(hit.lead_file).read_text(encoding="utf-8")
    return (
        "Details zu gespeicherten Ergebnissen können mit fetch_tool_call_result anhand der ID abgerufen werden.\n"
        + ET.tostring(root, encoding="unicode")
    )
