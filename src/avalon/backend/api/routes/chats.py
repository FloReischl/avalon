"""Persistent chat-management endpoints."""

from datetime import datetime
import json

from fastapi import APIRouter, Depends, HTTPException, Response, status

from avalon.shared.api_schemas import (
    ChatDetailResponse,
    ChatSearchResponse,
    ChatSummaryResponse,
    ProgressMessageResponse,
    TextMessageResponse,
    RenameChatRequest,
    SetChatPinnedRequest,
    ProactivePermissionResponse,
    ProactivePermissionUpdateRequest,
    SetChatAgentRequest,
    SetChatAgentResponse,
)
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.user_config import get_user_config
from avalon.backend.services.agent_assignment import (
    AgentUnavailableError,
    ChatAgentAssignmentService,
)
from avalon.backend.services.chat_operations import chat_operations
from avalon.backend.services.chat import (
    ChatBusyError,
    ChatMessageDeletionError,
    ChatMessageNotFoundError,
    ChatNotFoundError,
    ChatService,
)
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.state import get_avalon_state

from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.chat_embedding_repository import ChatEmbeddingRepository
from avalon.backend.services.embeddings import EmbeddingService
from avalon.backend.services.semantic_search import SemanticSearch
from avalon.backend.models_config import get_models_config
from avalon.backend.persistence.models import TechnicalMessage, TextMessage
from avalon.backend.persistence.database import (
    create_database_engine,
    create_session_factory,
)

router = APIRouter(prefix="/chats", tags=["chats"])


def get_chat_repository():
    """Create one persistent chat repository for the request."""
    engine = create_database_engine()
    repository = ChatRepository(create_session_factory(engine))

    try:
        yield repository
    finally:
        engine.dispose()


def get_chat_search_service(repository: ChatRepository = Depends(get_chat_repository)) -> SemanticSearch:
    models_config = get_models_config()
    return SemanticSearch(models_config, EmbeddingService.from_models_config(models_config),
                          ChatEmbeddingRepository(repository._session_factory))


def get_chat_deletion_service(
    repository: ChatRepository = Depends(get_chat_repository),
) -> ChatService:
    """Build the existing chat service for the deletion operation."""
    return ChatService(
        OllamaRuntime(), repository, agents=get_avalon_state().agents
    )


async def get_authorization_repository():
    engine = create_database_engine()
    repository = AuthorizationRepository(create_session_factory(engine))
    try:
        yield repository
    finally:
        engine.dispose()


def _agent_id(chat) -> int:
    """Return the agent required by a persisted chat."""
    return chat.agent.id if chat.agent is not None else chat.agent_id


def _summary_response(chat) -> ChatSummaryResponse:
    """Translate one persistent chat into its public summary schema."""
    agent_key = chat.agent.key if chat.agent is not None else None
    agent_name = chat.agent.name if chat.agent is not None else None
    agent_icon = chat.agent.icon if chat.agent is not None else None
    return ChatSummaryResponse(
        id=chat.id,
        model_key=chat.model_key,
        think_mode=chat.think_mode,
        title=chat.title,
        pinned=chat.pinned,
        agent_id=_agent_id(chat),
        agent_key=agent_key,
        agent_name=agent_name,
        agent_icon=agent_icon,
        created_at=chat.created_at,
        task_unread_status=chat.task_unread_status,
    )



@router.get("", response_model=list[ChatSummaryResponse])
def list_chats(
    repository: ChatRepository = Depends(get_chat_repository),
) -> list[ChatSummaryResponse]:
    """Return all persistent chats ordered by recent activity."""
    return [
        _summary_response(chat)
        for chat in repository.list_chats()
    ]


@router.get("/search", response_model=ChatSearchResponse)
async def search_chats(
    q: str = "",
    sort: str = "relevance",
    repository: ChatRepository = Depends(get_chat_repository),
    search: SemanticSearch = Depends(get_chat_search_service),
) -> ChatSearchResponse:
    """Search persisted chat titles and normal message contents."""
    if sort not in {"relevance", "newest"}:
        raise HTTPException(status_code=422, detail="sort must be 'relevance' or 'newest'.")
    results = await search.user_search(q, sort, repository)
    return ChatSearchResponse(total=len(results), results=results)


@router.get("/{chat_id}", response_model=ChatDetailResponse)
def get_chat(
    chat_id: int,
    repository: ChatRepository = Depends(get_chat_repository),
) -> ChatDetailResponse:
    """Return one persistent chat with its complete message history."""
    chat = repository.get_chat(chat_id)
    if chat is None:
        raise HTTPException(
            status_code=404,
            detail=f"Chat {chat_id} does not exist.",
        )
    repository.clear_task_unread(chat_id)
    chat.task_unread_status = None

    messages = repository.get_messages(chat_id)
    attachments_by_message = repository.get_attachments_for_messages(
        [message.id for message in messages]
    )

    return ChatDetailResponse(
        id=chat.id,
        model_key=chat.model_key,
        think_mode=chat.think_mode,
        title=chat.title,
        pinned=chat.pinned,
        agent_id=_agent_id(chat),
        agent_key=chat.agent.key if chat.agent is not None else None,
        agent_name=chat.agent.name if chat.agent is not None else None,
        agent_icon=chat.agent.icon if chat.agent is not None else None,
        created_at=chat.created_at,
        compression_error_code=chat.compression_error_code,

        messages=[
            TextMessageResponse(
                id=message.id,
                kind="text",
                role=message.role,
                content=message.content,
                agent_id=message.agent_id,
                source_task_id=message.source_task_id,
                source_task_name=message.source_task_name,
                created_at=message.created_at,
                attachments=[
                    {
                        "id": attachment.id,
                        "original_file_name": attachment.original_file_name,
                        "mime_type": attachment.mime_type,
                        "size": attachment.size,
                        "created_at": attachment.created_at,
                    }
                    for attachment in attachments_by_message.get(message.id, [])
                ],
            )
            if isinstance(message, TextMessage)
            else ProgressMessageResponse(
                id=message.id,
                kind="progress",
                agent_id=message.agent_id,
                source_task_id=message.source_task_id,
                source_task_name=message.source_task_name,
                created_at=message.created_at,
                updated_at=message.updated_at,
                messages=json.loads(message.messages),
                workflow_execution={
                    "id": message.workflow_execution.id,
                    "workflow_key": message.workflow_execution.workflow_key,
                    "state": message.workflow_execution.state,
                },
            )
            for message in messages
            if isinstance(message, TextMessage) or (isinstance(message, TechnicalMessage) and message.display)
        ],
    )


@router.put("/{chat_id}/agent", response_model=SetChatAgentResponse)
def set_chat_agent(
    chat_id: int,
    request: SetChatAgentRequest,
    repository: ChatRepository = Depends(get_chat_repository),
) -> SetChatAgentResponse:
    """Assign a configured agent using the same operation as /agent invite."""
    if not chat_operations.try_acquire(chat_id):
        raise HTTPException(
            status_code=409,
            detail="Chat has an active operation.",
        )
    assignment = ChatAgentAssignmentService(repository, get_avalon_state().agents)
    try:
        agent = assignment.assign(chat_id, request.agent_key)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AgentUnavailableError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        chat_operations.release(chat_id)
    return SetChatAgentResponse(chat_id=chat_id, agent_key=agent.key)


@router.patch("/{chat_id}", response_model=ChatSummaryResponse)
def rename_chat(
    chat_id: int,
    request: RenameChatRequest,
    repository: ChatRepository = Depends(get_chat_repository),
) -> ChatSummaryResponse:
    """Rename one persistent chat manually."""
    try:
        chat = repository.rename_chat(chat_id, request.title)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail=f"Chat {chat_id} does not exist.",
        )

    return _summary_response(chat)


@router.patch("/{chat_id}/pinned", response_model=ChatSummaryResponse)
def set_chat_pinned(
    chat_id: int,
    request: SetChatPinnedRequest,
    repository: ChatRepository = Depends(get_chat_repository),
) -> ChatSummaryResponse:
    """Persist the pinned state of one chat."""
    chat = repository.set_pinned(chat_id, request.pinned)
    if chat is None:
        raise HTTPException(
            status_code=404,
            detail=f"Chat {chat_id} does not exist.",
        )

    return _summary_response(chat)


def _proactive_permissions(
    chat_id: int,
    repository: AuthorizationRepository,
    default_chat_agent_key: str = "default",
) -> list[ProactivePermissionResponse]:
    agent_id = repository.get_agent_id_for_chat(
        chat_id
    )
    if agent_id is None:
        raise HTTPException(status_code=404, detail=f"Chat {chat_id} does not exist.")
    now = datetime.now()
    result: list[ProactivePermissionResponse] = []
    for permission, catalog in repository.get_active_permission_sets(agent_id):
        grant = repository.get_active_grant(permission.id, now)
        if permission.validity_type == "range" and grant is None:
            continue
        result.append(
            ProactivePermissionResponse(
                id=permission.id,
                context=catalog.context,
                key=catalog.key,
                validity_type=permission.validity_type,
                default_expiry=permission.default_expiry,
                grant=(
                    {"id": grant.id, "expires_at": grant.valid_to}
                    if grant is not None else None
                ),
                read_only=permission.validity_type == "range",
            )
        )
    return result


@router.get("/{chat_id}/permissions", response_model=list[ProactivePermissionResponse])
def list_proactive_permissions(
    chat_id: int,
    repository: AuthorizationRepository = Depends(get_authorization_repository),
) -> list[ProactivePermissionResponse]:
    """Show active grants/configured permissions for one chat's agent."""
    return _proactive_permissions(
        chat_id, repository, get_user_config().chat.agent_key
    )


@router.put("/{chat_id}/permissions/{permission_id}", response_model=ProactivePermissionResponse)
def save_proactive_permission(
    chat_id: int,
    permission_id: int,
    request: ProactivePermissionUpdateRequest,
    repository: AuthorizationRepository = Depends(get_authorization_repository),
) -> ProactivePermissionResponse:
    """Directly persist a proactive duration or permanent grant for this chat."""
    agent_id = repository.get_agent_id_for_chat(chat_id)
    if agent_id is None:
        raise HTTPException(status_code=404, detail=f"Chat {chat_id} does not exist.")
    permission = next(
        (
            definition
            for definition, _ in repository.get_active_permission_sets(agent_id)
            if definition.id == permission_id
        ),
        None,
    )
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission does not belong to this chat.")
    if permission.validity_type == "range":
        raise HTTPException(status_code=422, detail="Range grants cannot be modified proactivity.")
    now = datetime.now()
    try:
        if request.granted:
            repository.save_proactive_grant(
                permission.id, permission.validity_type, request.expires_at, now
            )
        else:
            repository.revoke_proactive_grant(permission.id, now)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return next(
        item
        for item in _proactive_permissions(
            chat_id, repository, get_user_config().chat.agent_key
        )
        if item.id == permission_id
    )


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(

    chat_id: int,
    repository: ChatRepository = Depends(get_chat_repository),
) -> Response:
    """Physically delete one persistent chat and its messages."""
    if not repository.delete_chat(chat_id):
        raise HTTPException(
            status_code=404,
            detail=f"Chat {chat_id} does not exist.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{chat_id}/messages/{message_id}/following",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_messages_following(
    chat_id: int,
    message_id: int,
    service: ChatService = Depends(get_chat_deletion_service),
) -> Response:
    """Delete a user message and every later chat message."""
    operation = chat_operations.try_acquire_operation(chat_id)
    if operation is None:
        raise HTTPException(status_code=409, detail="Chat has an active operation.")
    try:
        await service.delete_messages_from(chat_id, message_id)
    except (ChatNotFoundError, ChatMessageNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ChatMessageDeletionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ChatBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    finally:
        operation.release()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
