"""Ollama embeddings for agent long-term memory."""

import httpx

from avalon.backend.config import settings
from avalon.backend.models_config import ModelsConfig


class EmbeddingService:
    """Create validated embeddings without interacting with the chat runtime."""

    def __init__(self, base_url: str, model: str = settings.embedding_model) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model

    @classmethod
    def from_models_config(cls, models_config: ModelsConfig) -> "EmbeddingService":
        return cls(models_config.embedding_base_url)

    async def embed(self, content: str) -> list[float]:
        if not content.strip():
            raise ValueError("Embedding content must not be empty.")

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/embed",
                json={"model": self._model, "input": content},
            )
            response.raise_for_status()

        data = response.json()
        embeddings = data.get("embeddings") if isinstance(data, dict) else None
        if not isinstance(embeddings, list) or len(embeddings) != 1:
            raise ValueError("Invalid Ollama embedding response.")
        embedding = embeddings[0]
        if (
            not isinstance(embedding, list)
            or len(embedding) != settings.embedding_dimension
            or not all(isinstance(value, (int, float)) for value in embedding)
        ):
            raise ValueError("Invalid Ollama embedding response.")
        return [float(value) for value in embedding]
