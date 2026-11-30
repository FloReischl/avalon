"""Small client SDK for Avalon workflow scripts."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sys
from datetime import datetime
from dataclasses import dataclass, field
from typing import Any, Literal, Optional, cast

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.services.models import NewsContentResponse, NewsSearchResult

from .confirmation import ConfirmationTable

WORKFLOWS_LOG_FILE = "/tmp/avalon/workflows.log"
DEFAULT = object()


@dataclass
class MailCategoriesBatchItem:
    """DTO for a single item in a mail categories batch operation."""

    message_id: str
    categories: list[str] = field(default_factory=list)
    archive: bool = False
    mark_unread: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "categories": self.categories,
            "archive": self.archive,
            "mark_unread": self.mark_unread,
        }


class ConfirmationCancelled(Exception):
    """The user cancelled a workflow confirmation in Avalon."""


class AvalonWorkflowClient:
    """Thin client around the Avalon APIs exposed to workflow scripts."""

    def __init__(
        self,
        envelope: dict[str, Any],
        *,
        timeout: float = 60 * 60,
    ) -> None:
        avalon = envelope["avalon"]

        self.payload = envelope.get("payload")
        self.backend_url = str(avalon["backend_url"]).rstrip("/")
        self.workflow_execution_id = int(avalon["workflow_execution_id"])
        self.bearer_token = str(avalon["bearer_token"])
        self.non_interactive = bool(avalon.get("non_interactive", False))
        self.model_persona = avalon.get("model_persona")
        self.model_instructions = avalon.get("model_instructions")
        self.model_context = avalon.get("model_context")
        self.current_datetime = avalon.get("current_datetime")

        self._timeout = timeout
        self._progress_content: list[str] = []

    @classmethod
    def from_stdin(cls, *, timeout: float = 60 * 60) -> "AvalonWorkflowClient":
        envelope = json.load(sys.stdin)
        if not isinstance(envelope, dict):
            raise ValueError("Workflow stdin must contain a JSON object.")
        return cls(envelope, timeout=timeout)

    def log(self, message: str) -> None:
        print(f"[workflow] {message}", file=sys.stderr, flush=True)

    async def close(self) -> None:
        """The transport is closed after each request."""

    async def __aenter__(self) -> "AvalonWorkflowClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    def _headers(self) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.bearer_token}"}
        if self.non_interactive:
            headers["X-Avalon-Non-Interactive"] = "true"
        return headers

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, object],
    ) -> Any:
        async with httpx2.AsyncClient(
            headers=self._headers(),
            timeout=self._timeout,
        ) as http:
            transport = streamable_http_client(
                f"{self.backend_url}/mcp",
                http_client=http,
            )
            async with Client(transport) as client:
                result = await client.call_tool(name, arguments)

        if result.is_error:
            try:
                scontent = str(result.content)
            except:
                scontent = "<unknown content>"
            raise RuntimeError(f"Error while MCP tool call '{name}':\nResponse content: {scontent}")

        return self._tool_result(result)

    async def set_mail_provider(self, provider: Literal["gmail", "mailbox"]) -> None:
        await self.call_tool("mail.set_provider", {"provider": provider})

    async def get_mail_provider_stats(self) -> dict[str, object]:
        return cast(
            dict[str, object],
            await self.call_tool("mail.get_provider_stats", {}),
        )

    async def get_mail_messages(
        self,
        category: str,
        *,
        since: datetime | None = None,
        before: datetime | None = None,
    ) -> list[dict[str, object]]:
        return self._result_list(
            await self.call_tool(
                "mail.get_messages",
                {"category": category, "since": since, "before": before},
            )
        )

    async def get_mail_messages_by_thread(
        self,
        thread_id: str,
    ) -> list[dict[str, object]]:
        return self._result_list(
            await self.call_tool(
                "mail.get_messages_by_thread",
                {"thread_id": thread_id},
            )
        )

    async def get_mail(
        self,
        message_id: str,
        *,
        as_text: bool = True,
    ) -> dict[str, object]:
        return cast(
            dict[str, object],
            await self.call_tool(
                "mail.get_mail",
                {"message_id": message_id, "as_text": as_text},
            ),
        )

    async def get_mail_attachment(
        self,
        message_id: str,
        attachment_id: str,
    ) -> dict[str, str]:
        return cast(
            dict[str, str],
            await self.call_tool(
                "mail.get_attachment",
                {"message_id": message_id, "attachment_id": attachment_id},
            ),
        )

    async def get_mail_categories(self) -> list[str]:
        return self._result_list(await self.call_tool("mail.get_categories", {}))

    async def create_mail_categories(self, categories: list[str]) -> None:
        await self.call_tool("mail.create_categories", {"categories": categories})

    async def set_mail_categories(
        self,
        message_id: str,
        categories: list[str],
        *,
        archive: bool = False,
        mark_unread: bool | None = None,
    ) -> None:
        await self.call_tool(
            "mail.set_categories",
            {
                "message_id": message_id,
                "categories": categories,
                "archive": archive,
                "mark_unread": mark_unread,
            },
        )

    async def set_mail_categories_batch(
        self,
        items: list[MailCategoriesBatchItem] | list[dict[str, Any]],
    ) -> None:
        serialized_items = [
            item.to_dict() if isinstance(item, MailCategoriesBatchItem) else item
            for item in items
        ]
        return await self.call_tool(
            "mail.set_categories_batch",
            {"items": serialized_items},
        )

    async def unset_mail_categories(
        self,
        message_id: str,
        categories: list[str],
    ) -> None:
        await self.call_tool(
            "mail.unset_categories",
            {"message_id": message_id, "categories": categories},
        )

    async def llm(
        self,
        prompt: str,
        *,
        persona: Optional[str] | Any = DEFAULT,
        instructions: Optional[str] | Any = DEFAULT,
        context: Optional[str] | Any = DEFAULT,
    ) -> str:
        messages: list[dict[str, str]] = []

        # persona
        active_persona = self.model_persona if persona is DEFAULT else persona
        if active_persona:
            self._append_system(messages, active_persona)

        # instructions
        active_instructions = (
            self.model_instructions if instructions is DEFAULT else instructions
        )
        if active_instructions:
            self._append_system(messages, active_instructions)

        # context
        self._append_context(messages, context)

        self._append_system(messages, self.current_datetime)
        messages.append({"role": "user", "content": prompt})

        async with httpx2.AsyncClient(
            headers=self._headers(),
            timeout=self._timeout,
        ) as http:
            response = await http.post(
                f"{self.backend_url}/api/v1/llm/text",
                json={"messages": messages},
            )
            response.raise_for_status()
            body = response.json()

        content = body.get("content")
        if not isinstance(content, str) or not content:
            raise RuntimeError("Avalon LLM returned no text content.")
        return content

    async def progress(self, message: str) -> None:
        if not message:
            raise ValueError("Progress message must not be empty.")

        self._progress_content.append(message)

        async with httpx2.AsyncClient(
            headers=self._headers(),
            timeout=self._timeout,
        ) as http:
            response = await http.patch(
                f"{self.backend_url}/api/v1/workflow-executions/"
                f"{self.workflow_execution_id}/runtime",
                json={"progress_content": self._progress_content},
            )
            response.raise_for_status()

    async def create_audio(self, content: str, output_file: Path, voice: Literal["default", "annett", "gabriele", "josie", "luise", "fast", "podcast", "erotic"] = "default"):
        if not content:
            raise ValueError("Content must not be empty.")

        await self.call_tool(
            "content.create-audio",
            {
                "content": content,
                "output_file": str(output_file),
                "voice": voice,
            },
        )

    async def web_news_search(self, query: str, max_results: int = 5, days: int = 1) -> list[NewsSearchResult]:
        """[ { 'title': '...', 'url': 'https://...', 'teaser': '...', 'published_date', '...' } ]"""

        return [NewsSearchResult.model_validate(item) for item in self._result_list(
            await self.call_tool(
                "web.news_search",
                {
                    "topic": query,
                    "days": days,
                    "max_results": max_results,
                },
            )
        )]

    async def web_news_get_content(self, urls: str | list[str], query: str = "") -> list[NewsContentResponse]:
        """[ { 'url': '...', 'content': '...' }]"""

        if isinstance(urls, str):
            urls = [urls]
        return [NewsContentResponse.model_validate(item) for item in self._result_list(
            await self.call_tool(
                "web.news_get_content",
                {
                    "urls": urls,
                    "topic": query
                },
            )
         )]

    async def add_agent_message(self, message: str) -> None:
        if not message:
            raise ValueError("Progress message must not be empty.")

        async with httpx2.AsyncClient(
            headers=self._headers(),
            timeout=self._timeout,
        ) as http:
            response = await http.post(
                f"{self.backend_url}/api/v1/workflow-executions/"
                f"{self.workflow_execution_id}/agent-message",
                json={"message": message},
            )
            response.raise_for_status()

    async def confirm(
        self,
        confirmation: ConfirmationTable | dict[str, object],
    ) -> list[dict[str, object]]:
        """Wait for the user to review workflow rows in Avalon."""
        if isinstance(confirmation, ConfirmationTable):
            payload = confirmation.to_dict()
        elif isinstance(confirmation, dict):
            payload = confirmation
        else:
            raise TypeError("confirmation must be ConfirmationTable or dict.")

        async with httpx2.AsyncClient(
            headers=self._headers(),
            timeout=self._timeout,
        ) as http:
            response = await http.post(
                f"{self.backend_url}/api/v1/workflow-executions/"
                f"{self.workflow_execution_id}/confirmation",
                json=payload,
            )


        if response.status_code == 409:
            body = response.json()
            if isinstance(body, dict) and body.get("detail") == "workflow_confirmation_cancelled":
                raise ConfirmationCancelled

        response.raise_for_status()
        result = response.json()
        if not isinstance(result, list):
            raise RuntimeError("Avalon confirmation returned invalid rows.")
        return result

    def payload_as_list(self) -> list[Any]:
        payload = self.payload

        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "Workflow payload string must contain valid JSON."
                ) from exc

        if isinstance(payload, dict) and len(payload) == 1:
            payload = next(iter(payload.values()))

        if isinstance(payload, list):
            return payload

        raise ValueError(
            "Workflow payload must be a list or contain exactly one list value."
        )

    @staticmethod
    def _append_system(
        messages: list[dict[str, str]],
        value: object,
    ) -> None:
        if isinstance(value, str) and value:
            messages.append({"role": "system", "content": value})
            return

        if isinstance(value, list):
            content = "\n".join(
                item for item in value if isinstance(item, str) and item
            )
            if content:
                messages.append({"role": "system", "content": content})

    def _append_context(self, messages: list[dict[str, str]], active_context: Optional[list] | Any = DEFAULT) -> None:
        context = self.model_context
        if not isinstance(context, list):
            return

        for message in context:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            content = message.get("content")
            if role in {"system", "user", "assistant"} and isinstance(content, str) and content:
                messages.append({"role": role, "content": content})

    @staticmethod
    def _tool_result(result: object) -> Any:
        structured = getattr(result, "structured_content", None)
        if structured is not None:
            return structured

        for item in getattr(result, "content", []):
            text = getattr(item, "text", None)
            if not isinstance(text, str):
                continue
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text

        return None

    @staticmethod
    def _result_list(result: object) -> list[Any]:
        if not isinstance(result, dict) or not isinstance(result.get("result"), list):
            raise RuntimeError("MCP tool returned an invalid list result.")
        return result["result"]


def configure_logging() -> None:
    """Configure root logging to output all infos/errors to both stdout/stderr and log file."""
    log_path = Path(WORKFLOWS_LOG_FILE).expanduser()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    if not any(isinstance(h, logging.FileHandler) for h in root_logger.handlers):
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in root_logger.handlers):
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    # adjust lib loggings
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

