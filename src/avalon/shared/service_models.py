"""Shared response DTOs for application services and MCP tools."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from typing import Any


class WebSearchResult(BaseModel):
    """One normalized DuckDuckGo search result."""

    model_config = ConfigDict(extra="allow")

    title: str
    url: str
    snippet: str
    id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    __pydantic_extra__: dict[str, str]


class WebContentResponse(BaseModel):
    """Extracted textual content of one web resource."""

    url: str
    content: str
    truncated: bool
    id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    notice: str | None = Field(default=None, exclude_if=lambda value: value is None)


class AiWebSearchResult(BaseModel):
    """One Tavily general web search result."""

    title: str
    url: str
    snippet: str
    published_date: str | None
    score: float
    id: str | None = Field(default=None, exclude_if=lambda value: value is None)


class AiWebContentResponse(BaseModel):
    """Extracted content of one web resource."""

    url: str
    content: str
    id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    truncated: bool = Field(default=False, exclude_if=lambda value: not value)
    notice: str | None = Field(default=None, exclude_if=lambda value: value is None)


class ToolCallResultPage(BaseModel):
    content: str
    total_length: int
    offset_characters: int
    returned_characters: int
    has_more: bool
    next_offset: int


class WebSearchResponse(BaseModel):
    """Search invocation and its individual results."""

    id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    tool: str | None = Field(default=None, exclude_if=lambda value: value is None)
    query: str | None = Field(default=None, exclude_if=lambda value: value is None)
    timestamp: str | None = Field(default=None, exclude_if=lambda value: value is None)
    result_ids: list[str] | None = Field(default=None, exclude_if=lambda value: value is None)
    result: list[WebSearchResult]


class AiWebSearchResponse(BaseModel):
    """AI search invocation and its individual results."""

    id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    tool: str | None = Field(default=None, exclude_if=lambda value: value is None)
    query: str | None = Field(default=None, exclude_if=lambda value: value is None)
    timestamp: str | None = Field(default=None, exclude_if=lambda value: value is None)
    result_ids: list[str] | None = Field(default=None, exclude_if=lambda value: value is None)
    result: list[AiWebSearchResult]


class NewsSearchResult(BaseModel):
    """One Tavily news search result."""

    title: str
    url: str
    snippet: str
    published_date: str | None
    score: float


class NewsContentResponse(BaseModel):
    """Extracted content of one news article."""

    url: str
    content: str


class MemoryResponse(BaseModel):
    """Persistent memory data exposed through MCP."""

    id: int
    content: str
    category: str | None
    tags: list[str]
    created_at: str
    updated_at: str

    @classmethod
    def from_memory(cls, memory: Any) -> "MemoryResponse":
        return cls(
            id=memory.id,
            content=memory.content,
            category=memory.category,
            tags=memory.tags,
            created_at=memory.created_at.isoformat() + "Z",
            updated_at=memory.updated_at.isoformat() + "Z",
        )


class MemorySearchResult(MemoryResponse):
    """Persistent memory data together with its semantic similarity."""

    similarity: float


class MemorySearchResponse(BaseModel):
    """The memory search response envelope."""

    memories: list[MemorySearchResult]


class MemoryDeletionResponse(BaseModel):
    """Confirmation of a deleted persistent memory."""

    id: int
    deleted: bool


class WorkflowExecutionResponse(BaseModel):
    """Identifier of a started workflow execution."""

    workflow_execution_id: int
