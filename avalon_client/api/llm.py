from datetime import datetime
from typing import Optional, Any

from ._base import ApiClientBase
from .models import LlmStatusResponse, LlmTextRequest, LlmTextResponse, SetLlmRequest

DEFAULT = object()

class LlmClient(ApiClientBase):
    async def get(self, *, timeout: float | None = None) -> LlmStatusResponse: 
        return await self._model(LlmStatusResponse, method='get', path='llm', timeout=timeout)
    
    async def set(self, request: SetLlmRequest, *, timeout: float | None = None) -> LlmStatusResponse: 
        return await self._model(LlmStatusResponse, method='put', path='llm', body=request, timeout=timeout)
    
    async def generate_text(self, 
                            request: LlmTextRequest, 
                            *, 
                            timeout: float | None = None,
                            persona: Optional[str] | Any = None,
                            instructions: Optional[str] | Any = None,
                            context: Optional[str] | Any = None,
                            ) -> LlmTextResponse: 
        messages: list[dict[str, str]] = []

        # persona
        if persona:
            self._append_system(messages, persona)

        # instructions
        if instructions:
            self._append_system(messages, instructions)

        # context
        self._append_context(messages, context)

        self._append_system(messages, datetime.now().isoformat())
        messages.append({"role": "user", "content": prompt})

        return await self._model(LlmTextResponse, method='post', path='llm/text', body=request, timeout=timeout)

    @staticmethod
    def _append_system(
        messages: list[dict[str, str]],
        value: object,
    ) -> None:
        if isinstance(value, str) and value:
            messages.append({"role": "system", "content": value})
            return

        if isinstance(value, list):
            content = "\n".join(
                item for item in value if isinstance(item, str) and item
            )
            if content:
                messages.append({"role": "system", "content": content})

    def _append_context(self, messages: list[dict[str, str]], active_context: Optional[list] | Any = DEFAULT) -> None:
        context = self.model_context
        if not isinstance(context, list):
            return

        for message in context:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            content = message.get("content")
            if role in {"system", "user", "assistant"} and isinstance(content, str) and content:
                messages.append({"role": role, "content": content})
