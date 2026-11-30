from app.services.models import MemoryDeletionResponse, MemoryResponse, MemorySearchResponse

from ._base import McpClientBase

class _UnsetCategory:
    pass


_UNSET_CATEGORY = _UnsetCategory()


class MemoriesClient(McpClientBase):
    async def forget_memory(self, id: int, *, timeout: float | None = None) -> MemoryDeletionResponse:
        return await self._model(MemoryDeletionResponse, "memories.forget_memory", {"id": id}, timeout=timeout)

    async def save_memory(self, content: str, category: str | None = None, tags: list[str] | None = None, *, timeout: float | None = None) -> MemoryResponse:
        return await self._model(MemoryResponse, "memories.save_memory", {"content": content, "category": category, "tags": tags}, timeout=timeout)

    async def search_memories(self, query: str, category: str | None = None, tags: list[str] | None = None, *, timeout: float | None = None) -> MemorySearchResponse:
        return await self._model(MemorySearchResponse, "memories.search_memories", {"query": query, "category": category, "tags": tags}, timeout=timeout)

    async def update_memory(self, id: int, content: str, category: str | None | _UnsetCategory = _UNSET_CATEGORY, tags: list[str] | None = None, *, timeout: float | None = None) -> MemoryResponse:
        arguments = {"id": id, "content": content, "tags": tags}
        if category is not _UNSET_CATEGORY:
            arguments["category"] = category
        return await self._model(MemoryResponse, "memories.update_memory", arguments, timeout=timeout)
