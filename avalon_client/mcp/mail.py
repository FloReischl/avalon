from datetime import datetime
from typing import Literal

from ._base import McpClientBase
from .models import BatchCategoryItem, Mail, MailAttachmentResponse, MailMessage, MailProviderStats


class MailClient(McpClientBase):
    async def create_categories(self, categories: list[str], *, timeout: float | None = None) -> None:
        await self._empty("mail.create_categories", {"categories": categories}, timeout=timeout)

    async def get_attachment(self, message_id: str, attachment_id: str, *, timeout: float | None = None) -> MailAttachmentResponse:
        return await self._model(MailAttachmentResponse, "mail.get_attachment", {"message_id": message_id, "attachment_id": attachment_id}, timeout=timeout)

    async def get_categories(self, *, timeout: float | None = None) -> list[str]:
        return await self._result("mail.get_categories", {}, timeout=timeout)

    async def get_mail(self, message_id: str, as_text: bool = True, *, timeout: float | None = None) -> Mail:
        return await self._model(Mail, "mail.get_mail", {"message_id": message_id, "as_text": as_text}, timeout=timeout)

    async def get_messages(self, category: str, since: datetime | None = None, before: datetime | None = None, *, timeout: float | None = None) -> list[MailMessage]:
        result = await self._result("mail.get_messages", {"category": category, "since": since, "before": before}, timeout=timeout)
        return [MailMessage.model_validate(item) for item in result]

    async def get_messages_by_thread(self, thread_id: str, *, timeout: float | None = None) -> list[MailMessage]:
        result = await self._result("mail.get_messages_by_thread", {"thread_id": thread_id}, timeout=timeout)
        return [MailMessage.model_validate(item) for item in result]

    async def get_provider_stats(self, *, timeout: float | None = None) -> MailProviderStats:
        return await self._model(MailProviderStats, "mail.get_provider_stats", {}, timeout=timeout)

    async def set_categories(self, message_id: str, categories: list[str], archive: bool = False, mark_unread: bool | None = None, *, timeout: float | None = None) -> None:
        await self._empty("mail.set_categories", {"message_id": message_id, "categories": categories, "archive": archive, "mark_unread": mark_unread}, timeout=timeout)

    async def set_categories_batch(self, items: list[BatchCategoryItem], *, timeout: float | None = None) -> None:
        await self._empty("mail.set_categories_batch", {"items": [item.model_dump(mode="json") for item in items]}, timeout=timeout)

    async def set_provider(self, provider: Literal["gmail", "mailbox"], *, timeout: float | None = None) -> None:
        await self._empty("mail.set_provider", {"provider": provider}, timeout=timeout)

    async def unset_categories(self, message_id: str, categories: list[str], *, timeout: float | None = None) -> None:
        await self._empty("mail.unset_categories", {"message_id": message_id, "categories": categories}, timeout=timeout)
