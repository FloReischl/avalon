"""Schemas returned by Avalon's typed MCP tools."""

from datetime import datetime
from pydantic import BaseModel, RootModel


class MailAttachment(BaseModel):
    name: str
    id: str
    mime_type: str


class MailSender(BaseModel):
    name: str
    email_address: str


class Mail(BaseModel):
    message_id: str
    is_read: bool
    internal_date: datetime
    subject: str
    sender: MailSender
    thread_id: str | None
    body_mime_type: str
    body_content: str
    attachments: list[MailAttachment]


class MailMessage(BaseModel):
    message_id: str
    thread_id: str | None
    internal_date: datetime
    subject: str
    sender: str
    is_read: bool


class MailAttachmentResponse(BaseModel):
    file_name: str
    mime_type: str
    content_base64: str


class MailProviderStats(BaseModel):
    all_messages_count: int
    inbox_messages_count: int
    inbox_unread_count: int
    oldest_message_date: datetime | None
    newest_message_date: datetime | None
    oldest_inbox_message_date: datetime | None


class BatchCategoryItem(BaseModel):
    message_id: str
    categories: list[str]
    archive: bool = False
    mark_unread: bool | None = None


class MemoryResponse(BaseModel):
    id: int
    content: str
    category: str | None
    tags: list[str] | None
    created_at: datetime
    updated_at: datetime
    similarity: float | None = None


class MemorySearchResponse(BaseModel):
    memories: list[MemoryResponse]


class StringBoolResponse(RootModel[dict[str, str | bool]]):
    pass


class StringResponse(RootModel[dict[str, str]]):
    pass


class NullableStringResponse(RootModel[dict[str, str | None]]):
    pass


class WorkflowExecutionResponse(RootModel[dict[str, int]]):
    pass


