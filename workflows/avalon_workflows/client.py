"""Small client SDK for Avalon workflow scripts."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sys
from datetime import datetime
from dataclasses import dataclass, field
from typing import Any, Literal, Optional

sys.path.insert(0, str(Path(__file__).parents[2]))

import httpx
from pydantic import TypeAdapter

from avalon_client import AvalonClient
from avalon_client.avalon_api import AvalonApiClient
from avalon_client.avalon_mcp import AvalonMcpClient
from app.api.schemas import (
    LlmTextMessage,
    LlmTextRequest,
    WorkflowAgentMessageRequest,
    WorkflowConfirmationRequest,
    WorkflowRuntimeUpdateRequest,
)
from app.mcp import BatchCategoryItem, MailProviderStats 
from app.mail.models import Mail, MailAttachmentResponse, MailMessage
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
        avalon_kwargs: dict[str, Any] = {
            "base_url": self.backend_url,
            "bearer_token": self.bearer_token,
            "timeout": timeout,
        }
        if self.non_interactive:
            avalon_kwargs["default_headers"] = {"X-Avalon-Non-Interactive": "true"}
        self._avalon = AvalonClient(**avalon_kwargs)

    @property
    def api(self) -> AvalonApiClient:
        return self._avalon.api

    @property
    def mcp(self) -> AvalonMcpClient:
        return self._avalon.mcp

    @classmethod
    def from_stdin(cls, *, timeout: float = 60 * 60) -> "AvalonWorkflowClient":
        envelope = json.load(sys.stdin)
        if not isinstance(envelope, dict):
            raise ValueError("Workflow stdin must contain a JSON object.")
        return cls(envelope, timeout=timeout)

    def log(self, message: str) -> None:
        print(f"[workflow] {message}", file=sys.stderr, flush=True)

    async def close(self) -> None:
        """Release resources held by the internal Avalon client."""
        await self._avalon.close()

    async def __aenter__(self) -> "AvalonWorkflowClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, object],
    ) -> Any:
        return await self._avalon.http.request_mcp_json(
            "call_tool", name, arguments, timeout=self._timeout
        )

    async def set_mail_provider(self, provider: Literal["gmail", "mailbox"]) -> None:
        await self._avalon.mcp.mail.set_provider(provider, timeout=self._timeout)

    async def get_mail_provider_stats(self) -> dict[str, object]:
        return TypeAdapter(MailProviderStats).dump_python(
            await self._avalon.mcp.mail.get_provider_stats(timeout=self._timeout), mode="json"
        )

    async def get_mail_messages(
        self,
        category: str,
        *,
        since: datetime | None = None,
        before: datetime | None = None,
    ) -> list[dict[str, object]]:
        messages = await self._avalon.mcp.mail.get_messages(
            category, since, before, timeout=self._timeout
        )
        return TypeAdapter(list[MailMessage]).dump_python(messages, mode="json")

    async def get_mail_messages_by_thread(
        self,
        thread_id: str,
    ) -> list[dict[str, object]]:
        messages = await self._avalon.mcp.mail.get_messages_by_thread(
            thread_id, timeout=self._timeout
        )
        return TypeAdapter(list[MailMessage]).dump_python(messages, mode="json")

    async def get_mail(
        self,
        message_id: str,
        *,
        as_text: bool = True,
    ) -> dict[str, object]:
        result = await self._avalon.mcp.mail.get_mail(
            message_id, as_text, timeout=self._timeout
        )
        return TypeAdapter(Mail).dump_python(result, mode="json")

    async def get_mail_attachment(
        self,
        message_id: str,
        attachment_id: str,
    ) -> dict[str, str]:
        result = await self._avalon.mcp.mail.get_attachment(
            message_id, attachment_id, timeout=self._timeout
        )
        return TypeAdapter(MailAttachmentResponse).dump_python(result, mode="json")

    async def get_mail_categories(self) -> list[str]:
        return await self._avalon.mcp.mail.get_categories(timeout=self._timeout)

    async def create_mail_categories(self, categories: list[str]) -> None:
        await self._avalon.mcp.mail.create_categories(categories, timeout=self._timeout)

    async def set_mail_categories(
        self,
        message_id: str,
        categories: list[str],
        *,
        archive: bool = False,
        mark_unread: bool | None = None,
    ) -> None:
        await self._avalon.mcp.mail.set_categories(
            message_id, categories, archive, mark_unread, timeout=self._timeout
        )

    async def set_mail_categories_batch(
        self,
        items: list[MailCategoriesBatchItem] | list[dict[str, Any]],
    ) -> None:
        serialized_items = [
            BatchCategoryItem(**
                item.to_dict() if isinstance(item, MailCategoriesBatchItem) else item
            )
            for item in items
        ]
        await self._avalon.mcp.mail.set_categories_batch(
            serialized_items, timeout=self._timeout
        )

    async def unset_mail_categories(
        self,
        message_id: str,
        categories: list[str],
    ) -> None:
        await self._avalon.mcp.mail.unset_categories(
            message_id, categories, timeout=self._timeout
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

        response = await self._avalon.api.llm.generate_text(
            LlmTextRequest(messages=[LlmTextMessage.model_validate(message) for message in messages]),
            timeout=self._timeout,
        )
        if not response.content:
            raise RuntimeError("Avalon LLM returned no text content.")
        return response.content

    async def progress(self, message: str) -> None:
        if not message:
            raise ValueError("Progress message must not be empty.")

        self._progress_content.append(message)

        await self._avalon.api.workflow_executions.update_runtime(
            execution_id=self.workflow_execution_id,
            request=WorkflowRuntimeUpdateRequest(progress_content=self._progress_content),
            timeout=self._timeout,
        )

    async def create_audio(self, content: str, output_file: Path, voice: Literal["default", "annett", "gabriele", "josie", "luise", "fast", "podcast"] = "default"):
        if not content:
            raise ValueError("Content must not be empty.")

        await self._avalon.mcp.content.create_audio(
            content, str(output_file), voice, timeout=self._timeout
        )

    async def web_news_search(self, query: str, max_results: int = 5, days: int = 1) -> list[NewsSearchResult]:
        return await self._avalon.mcp.web.news_search(
            query, days, max_results, timeout=self._timeout
        )

    async def web_news_get_content(self, urls: str | list[str], query: str = "") -> list[NewsContentResponse]:
        if isinstance(urls, str):
            urls = [urls]
        return await self._avalon.mcp.web.news_get_content(
            urls, query, timeout=self._timeout
        )

    async def add_agent_message(self, message: str) -> None:
        if not message:
            raise ValueError("Progress message must not be empty.")

        await self._avalon.api.workflow_executions.create_agent_message(
            execution_id=self.workflow_execution_id,
            request=WorkflowAgentMessageRequest(message=message),
            timeout=self._timeout,
        )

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

        try:
            return await self._avalon.api.workflow_executions.request_confirmation(
                execution_id=self.workflow_execution_id,
                request=WorkflowConfirmationRequest.model_validate(payload),
                timeout=self._timeout,
            )
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 409 and error.response.json().get("detail") == "workflow_confirmation_cancelled":
                raise ConfirmationCancelled from error
            raise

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
    logging.getLogger("httpcore").setLevel(logging.WARNING)

