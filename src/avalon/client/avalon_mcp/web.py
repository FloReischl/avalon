from typing import Literal

from .models import WebContentResponse, WebSearchResult

from ._base import McpClientBase


class WebClient(McpClientBase):
    async def httpx_fetch(self, url: str, *, timeout: float | None = None) -> WebContentResponse:
        return await self._model(WebContentResponse, "web.httpx_fetch", {"url": url}, timeout=timeout)

    async def serp_search(self, keywords: str, mode: Literal["text", "news"] = "text", timelimit: Literal["d", "w", "m"] | None = None, unseen: bool = False, *, timeout: float | None = None) -> list[WebSearchResult]:
        return await self._models(WebSearchResult, "web.serp_search", {"keywords": keywords, "mode": mode, "timelimit": timelimit, "unseen": unseen}, timeout=timeout)
