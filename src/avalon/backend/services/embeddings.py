"""Ollama embeddings for agent long-term memory."""

import logging
import time
from typing import Literal

import httpx

from avalon.backend.config import settings
from avalon.backend.models_config import ModelsConfig

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Create validated embeddings without interacting with the chat runtime."""

    def __init__(self, base_url: str, model: str, num_ctx: int, keep_alive: str = settings.embeddings_model_keep_alive) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._keep_alive = keep_alive
        self.num_ctx = num_ctx

    @classmethod
    def from_models_config(cls, models_config: ModelsConfig) -> "EmbeddingService":
        model = models_config.model_by_key(settings.embeddings_model_key)
        return cls(model.base_url, model.model, model.num_ctx)

    async def embed(self, content: str, *, task: Literal["document", "query"]) -> list[float]:
        if not content.strip():
            raise ValueError("Embedding content must not be empty.")

        async with httpx.AsyncClient(timeout=120.0) as client:
            started = time.perf_counter()
            try:
                response = await client.post(
                    f"{self._base_url}/api/embed",
                    json={"model": self._model, "input": f"search_{task}: {content}", "keep_alive": self._keep_alive},
                )
            finally:
                logger.debug("Embedding model call took %.3f s (task: %s)", time.perf_counter() - started, task)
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
