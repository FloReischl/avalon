"""Memory operations combining Ollama embeddings with persistence."""

from avalon.backend.persistence.memory_repository import MemoryRepository, _UNSET, _Unset
from avalon.backend.services.embeddings import EmbeddingService
from avalon.shared.service_models import MemoryResponse, MemorySearchResponse, MemorySearchResult


class MemoryService:
    """Run memory operations while keeping embedding and persistence separate."""

    def __init__(self, repository: MemoryRepository, embeddings: EmbeddingService) -> None:
        self._repository = repository
        self._embeddings = embeddings

    async def create(
        self, agent_id: int, content: str, category: str | None = None, tags: list[str] | None = None
    ) -> MemoryResponse:
        embedding = await self._embeddings.embed(content, task="document")
        return MemoryResponse.from_memory(
            self._repository.create(agent_id, content, embedding, category, tags)
        )

    async def search(
        self, agent_id: int, query: str, category: str | None = None, tags: list[str] | None = None
    ) -> MemorySearchResponse:
        embedding = await self._embeddings.embed(query, task="query")
        return MemorySearchResponse(
            memories=[
                MemorySearchResult(**MemoryResponse.from_memory(memory).model_dump(), similarity=similarity)
                for memory, similarity in self._repository.search(agent_id, embedding, category, tags)
            ]
        )

    async def update(
        self, agent_id: int, memory_id: int, content: str | None = None,
        category: str | None | _Unset = _UNSET, tags: list[str] | None = None,
    ) -> MemoryResponse:
        existing = self._repository.get(agent_id, memory_id)
        embedding = (
            await self._embeddings.embed(content, task="document")
            if content is not None and content != existing.content
            else None
        )
        if content == existing.content:
            content = None
        return MemoryResponse.from_memory(
            self._repository.update(agent_id, memory_id, content, embedding, category, tags)
        )

    async def delete(self, agent_id: int, memory_id: int) -> None:
        self._repository.delete(agent_id, memory_id)
