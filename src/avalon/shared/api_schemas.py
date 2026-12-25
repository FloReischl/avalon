"""Public request and response schemas."""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, StrictBool, model_validator



class HealthResponse(BaseModel):
    """Backend readiness information."""

    status: Literal["ok"] = "ok"
    service: str


class LogRecord(BaseModel):
    sequence: int
    line: str


class LogSnapshot(BaseModel):
    records: list[LogRecord]
    sequence: int

class UiSpriteRegionResponse(BaseModel):
    """One rectangular sprite region exposed to the frontend."""

    x: int
    y: int
    width: int
    height: int


class UiStandardImageResponse(BaseModel):
    """Static base image of the effective companion."""

    key: Literal["standard"] = "standard"
    url: str


class UiAnimationResponse(BaseModel):
    """One configured animation of the effective companion."""

    key: str
    category: str
    spriteSetUrl: str
    sprites: list[UiSpriteRegionResponse]


class UiCompanionResponse(BaseModel):
    """Frontend rendering configuration for the effective companion."""

    greetingAudioUrl: str
    standard: UiStandardImageResponse
    animations: list[UiAnimationResponse]


class UiConfigResponse(BaseModel):
    """Configuration intentionally exposed to the frontend."""

    name: str
    agentBearerToken: str
    defaultAgentKey: str
    companionZoom: float
    companion: UiCompanionResponse


class AgentTokenResponse(BaseModel):
    """Bearer token for one persisted agent."""

    agentBearerToken: str


class AgentResponse(BaseModel):
    """Public representation of one configured and persisted agent."""

    id: int
    key: str
    name: str
    icon: str
    portrait_url: str
    persona: str
    instructions: str
    voice: str


class ScheduledTaskRequest(BaseModel):
    name: str
    task_type: Literal["prompt", "workflow"]
    agent_id: int
    prompt: str | None = None
    workflow_key: str | None = None
    workflow_payload: str | dict | list | None = None
    use_context: bool = False
    schedule_type: Literal["daily", "weekly", "monthly"]
    schedule_time: str
    weekdays: list[int] | None = None
    month_day: int | None = None
    enabled: bool = True
    chat_id: int | None = None


class ScheduledTaskResponse(ScheduledTaskRequest):
    task_type: Literal["prompt", "workflow", "system"]
    id: int
    last_execution_at: datetime | None = None
    last_execution_status: Literal["completed", "failed", "interrupted"] | None = None
    next_execution_at: datetime
    runtime_status: Literal["queued", "running"] | None = None


class UserSettingsUpdateRequest(BaseModel):
    """Request payload for updating user settings."""

    companion_zoom: float | None = Field(default=None, ge=0.5, le=1.5)
    companionZoom: float | None = Field(default=None, ge=0.5, le=1.5)

    @model_validator(mode="after")
    def validate_zoom(self) -> Self:
        zoom = self.companion_zoom if self.companion_zoom is not None else self.companionZoom
        if zoom is None:
            raise ValueError("companion_zoom or companionZoom is required.")
        return self


class ChatRequest(BaseModel):

    """One new text-chat turn."""

    chat_id: int | None = Field(default=None, gt=0)
    message: str = Field(min_length=1)
    agent_key: str | None = None
    model_key: str | None = None
    think_mode: StrictBool | Literal["auto"] | None = None


class WorkflowAgentMessageRequest(BaseModel):
    """One assistant message emitted by a running workflow."""

    message: str = Field(min_length=1)


class AuthorizationDecisionRequest(BaseModel):
    """One browser decision for a pending authorization request."""

    approved_item_indexes: list[int] = Field(default_factory=list)
    duration_seconds: int | None = Field(default=None, ge=1, le=365 * 24 * 60 * 60)


class PendingAuthorizationRequestResponse(BaseModel):
    id: str
    context: str
    key: str
    items: list[str]
    validity_type: Literal["permanent", "duration", "range"]
    default_expiry: int
    source_label: str


class ProactivePermissionGrantResponse(BaseModel):
    id: int
    expires_at: datetime


class ProactivePermissionResponse(BaseModel):
    id: int
    context: str
    key: str
    validity_type: Literal["permanent", "duration", "range"]
    default_expiry: int
    grant: ProactivePermissionGrantResponse | None = None
    read_only: bool = False


class ProactivePermissionUpdateRequest(BaseModel):
    granted: bool = True
    expires_at: datetime | None = None


class ConversationMessage(BaseModel):
    """One previous plain-text conversation message."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class LlmModelResponse(BaseModel):
    """One selectable configured LLM and its Ollama runtime model."""

    key: str
    model: str


class LlmStatusResponse(BaseModel):
    """The active process-local LLM and the configured catalog."""

    active_model: str
    models: list[LlmModelResponse]
    think_support: bool
    think_mode: StrictBool | Literal["auto"] | None


class SetLlmRequest(BaseModel):
    """Requested configured LLM key."""

    key: str = Field(min_length=1)


class LlmTextMessage(BaseModel):
    """One message passed directly to the configured text model."""

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class LlmTextRequest(BaseModel):
    """Stateless non-streaming text inference request."""

    messages: list[LlmTextMessage] = Field(min_length=1)
    model_key: str | None = Field(default=None, min_length=1)
    think_mode: bool | None = Field(default=None, strict=True)
    output_json_schema: dict[str, object] | None = Field(
        default=None,
        description="JSON schema for the output; None leaves the response as unconstrained free text.",
    )


class LlmTextResponse(BaseModel):
    """Stateless text inference result."""

    content: str


class TextMessageResponse(BaseModel):
    id: int
    kind: Literal["text"] = "text"
    role: Literal["user", "assistant"]
    content: str
    agent_id: int | None = None
    source_task_id: int | None = None
    source_task_name: str | None = None
    created_at: datetime
    attachments: list["AttachmentResponse"] = Field(default_factory=list)


class ProgressMessageResponse(BaseModel):
    id: int
    kind: Literal["progress"] = "progress"
    agent_id: int | None = None
    source_task_id: int | None = None
    source_task_name: str | None = None
    created_at: datetime
    updated_at: datetime
    messages: list[str]
    workflow_execution: "WorkflowExecutionResponse"


class WorkflowExecutionResponse(BaseModel):
    id: int
    workflow_key: str
    state: Literal["running", "pending", "completed", "failed", "aborted"]


class AttachmentResponse(BaseModel):
    """Metadata for one immutable attachment exposed to the UI."""

    id: int
    original_file_name: str
    mime_type: str
    size: int
    created_at: datetime


class SetChatAgentRequest(BaseModel):
    """Assign a configured agent to an existing chat."""

    agent_key: str = Field(min_length=1)


class SetChatAgentResponse(BaseModel):
    chat_id: int
    agent_key: str


class ChatSummaryResponse(BaseModel):
    """One persistent chat for sidebar-style listings."""

    model_key: str | None = None
    think_mode: bool | None = None

    id: int
    title: str
    pinned: bool
    agent_id: int
    agent_key: str | None = None
    agent_name: str | None = None
    agent_icon: str | None = None
    created_at: datetime
    task_unread_status: Literal["unread", "error"] | None = None



class ChatDetailResponse(ChatSummaryResponse):
    """One persistent chat including its complete message history."""

    messages: list[TextMessageResponse | ProgressMessageResponse]
    compression_error_code: str | None = None


class ChatSearchResultResponse(BaseModel):
    """One chat found by the local full-text search."""

    chat_id: int
    title: str
    snippet: str | None = None
    last_message_at: datetime | None = None


class ChatSearchResponse(BaseModel):
    """The complete result set for one chat search query."""

    total: int
    results: list[ChatSearchResultResponse]


class RenameChatRequest(BaseModel):
    """Requested manual title for one persistent chat."""

    title: str = Field(min_length=1, max_length=200)


class SetChatPinnedRequest(BaseModel):
    """Requested pinned state for one persistent chat."""

    pinned: bool


class AudioResponseRequest(BaseModel):

    """Conversation context accompanying a completed audio turn."""

    chat_id: int | None = Field(default=None, gt=0)
    messages: list[ConversationMessage] = Field(default_factory=list)
    think_mode: StrictBool | Literal["auto"] | None = None
    agent_key: str | None = None
    model_key: str | None = None


class AudioCallStartRequest(BaseModel):
    """Start Avalon's one companion audio call, optionally bound to a chat."""

    chat_id: int | None = Field(default=None, gt=0)
    agent_key: str = "default"
    think_mode: StrictBool | Literal["auto"] | None = None
    model_key: str | None = None


class AudioCallStatusResponse(BaseModel):
    """Frontend-visible state of Avalon's one companion audio call."""

    active: bool
    chat_id: int | None
    turn_active: bool
    pending_speech: str | None = None


class TtsRequest(BaseModel):
    """Plain text to synthesize as local speech."""

    text: str = Field(min_length=1)
    agent_id: int | None = None


class TtsPlaybackEndedRequest(BaseModel):
    """Identify the playback that has stopped in the frontend."""

    playback_id: str = Field(min_length=1)


class WorkflowRuntimeUpdateRequest(BaseModel):
    state: Literal["running", "pending", "completed", "failed", "aborted"] | None = None
    progress_content: list[str] | None = None


class WorkflowRuntimeUpdateResponse(BaseModel):
    changed: bool


class WorkflowConfirmationRequest(BaseModel):
    confirmation_schema: object = Field(alias="schema")
    rows: object


class WorkflowConfirmationSubmitRequest(BaseModel):
    rows: object


class WorkflowConfirmationResponse(BaseModel):
    id: str
    execution_id: int
    confirmation_schema: dict[str, object] = Field(alias="schema")
    rows: list[dict[str, object]]
