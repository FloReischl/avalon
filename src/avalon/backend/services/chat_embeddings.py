"""Incremental background indexing of chat search documents."""

import logging

logger = logging.getLogger(__name__)


async def index_chat_embeddings(repository, embeddings):
    failures = 0
    limit = embeddings.num_ctx * 2
    for document in repository.pending():
        try:
            content = document.content
            if len(content) > limit:
                content = content[:limit] + "..."
            vector = await embeddings.embed(content, task="document")
            repository.store(document, vector)
        except Exception:
            failures += 1
            logger.exception("Chat embedding failed for chat %s, %s, message %s",
                             document.chat_id, document.kind, document.agent_message_id)
            if failures == 5:
                break
    if failures:
        raise RuntimeError(f"Chat embedding failed for {failures} document(s).")
