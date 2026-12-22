"""Token-estimated Markdown chunking for tool summaries."""

import semchunk


class MarkdownChunker:
    def __init__(self, chunk_tokens: int) -> None:
        self._chunker = semchunk.chunkerify(lambda text: max(1, len(text) // 3), chunk_tokens)

    def chunk(self, markdown: str) -> list[str]:
        return self._chunker(markdown)
