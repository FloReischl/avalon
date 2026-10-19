"""Public, provider-neutral mail value objects."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MailMessage:
    message_id: str
    thread_id: str | None
    internal_date: datetime
    subject: str
    sender: str
    is_read: bool


@dataclass(frozen=True)
class MailSender:
    name: str
    email_address: str


@dataclass(frozen=True)
class MailAttachment:
    name: str
    id: str
    mime_type: str


@dataclass(frozen=True)
class MailAttachmentContent:
    """The immutable bytes and metadata of one mail attachment."""

    file_name: str
    mime_type: str
    content: bytes


@dataclass(frozen=True)
class MailAttachmentResponse:
    """MCP-safe representation of one mail attachment."""

    file_name: str
    mime_type: str
    content_base64: str


@dataclass(frozen=True)
class Mail:
    message_id: str
    is_read: bool
    internal_date: datetime
    subject: str
    sender: MailSender
    thread_id: str | None
    body_mime_type: str
    body_content: str
    attachments: list[MailAttachment]


@dataclass(frozen=True)
class MailProviderStats:
    all_messages_count: int
    inbox_messages_count: int
    inbox_unread_count: int
    oldest_message_date: datetime | None
    newest_message_date: datetime | None
    oldest_inbox_message_date: datetime | None


@dataclass(frozen=True)
class BatchCategoryItem:
    message_id: str
    categories: list[str]
    archive: bool = False
    mark_unread: bool | None = None


@dataclass(frozen=True)
class BatchCategorySuccessItem:
    message_id: str
    categories: list[str]
    archive: bool
    mark_unread: bool | None


@dataclass(frozen=True)
class BatchCategoryFailedItem:
    message_id: str
    categories: list[str]
    archive: bool
    mark_unread: bool | None
    error: str


@dataclass(frozen=True)
class BatchCategoryResult:
    succeeded: list[BatchCategorySuccessItem]
    failed: list[BatchCategoryFailedItem]

