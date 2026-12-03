from app.api.schemas import (
    ChatDetailResponse, ChatSearchResponse, ChatSummaryResponse,
    ProactivePermissionResponse, ProactivePermissionUpdateRequest,
    RenameChatRequest, SetChatAgentRequest, SetChatAgentResponse, SetChatPinnedRequest,
)

from ._base import ApiClientBase


class ChatsClient(ApiClientBase):
    async def get_all(self, *, timeout: float | None = None) -> list[ChatSummaryResponse]:
        return await self._models(ChatSummaryResponse, method="get", path="chats", timeout=timeout)

    async def search(
        self, *, q: str | None = None, sort: str | None = None, timeout: float | None = None
    ) -> ChatSearchResponse:
        params = {key: value for key, value in {"q": q, "sort": sort}.items() if value is not None}
        return await self._model(
            ChatSearchResponse, method="get", path="chats/search", params=params, timeout=timeout
        )

    async def delete(self, *, chat_id: int, timeout: float | None = None) -> None:
        await self._empty(method="delete", path=f"chats/{chat_id}", timeout=timeout)

    async def get(self, *, chat_id: int, timeout: float | None = None) -> ChatDetailResponse:
        return await self._model(
            ChatDetailResponse, method="get", path=f"chats/{chat_id}", timeout=timeout
        )

    async def rename(
        self, *, chat_id: int, request: RenameChatRequest, timeout: float | None = None
    ) -> ChatSummaryResponse:
        return await self._model(
            ChatSummaryResponse, method="patch", path=f"chats/{chat_id}", body=request,
            timeout=timeout,
        )

    async def set_agent(
        self, *, chat_id: int, request: SetChatAgentRequest, timeout: float | None = None
    ) -> SetChatAgentResponse:
        return await self._model(
            SetChatAgentResponse, method="put", path=f"chats/{chat_id}/agent", body=request,
            timeout=timeout,
        )

    async def delete_following_messages(
        self, *, chat_id: int, message_id: int, timeout: float | None = None
    ) -> None:
        await self._empty(
            method="delete", path=f"chats/{chat_id}/messages/{message_id}/following",
            timeout=timeout,
        )

    async def get_permissions(
        self, *, chat_id: int, timeout: float | None = None
    ) -> list[ProactivePermissionResponse]:
        return await self._models(
            ProactivePermissionResponse, method="get", path=f"chats/{chat_id}/permissions",
            timeout=timeout,
        )

    async def set_permission(
        self, *, chat_id: int, permission_id: int,
        request: ProactivePermissionUpdateRequest, timeout: float | None = None,
    ) -> ProactivePermissionResponse:
        return await self._model(
            ProactivePermissionResponse, method="put",
            path=f"chats/{chat_id}/permissions/{permission_id}", body=request, timeout=timeout,
        )

    async def set_pinned(
        self, *, chat_id: int, request: SetChatPinnedRequest, timeout: float | None = None
    ) -> ChatSummaryResponse:
        return await self._model(
            ChatSummaryResponse, method="patch", path=f"chats/{chat_id}/pinned", body=request,
            timeout=timeout,
        )
