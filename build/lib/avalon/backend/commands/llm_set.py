from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.state import AvalonState

from .base import CommandContext

class LlmSwitchConflictError(RuntimeError):
    """Raised when the runtime cannot accept a model switch right now."""


class UnknownLlmError(ValueError):
    """Raised when a configured LLM key cannot be found."""


class LlmCommand:
    """Select the process-local current LLM."""

    key = "llm set"

    def __init__(
        self,
        state: AvalonState,
        runtime: OllamaRuntime,
    ) -> None:
        self._state = state
        self._runtime = runtime

    def get_help(self) -> str:
        llms = "\n".join(f"  {llm.key}" for llm in self._state.llms)
        if not llms:
            llms = "  (none)"
        return (
            "/llm set <llm>\n\n"
            "Changes the active LLM.\n\n"
            f"Available LLMs:\n{llms}"
        )

    async def switch(self, key: str) -> str:
        """Activate a configured model using the command's switch operation."""
        if self._state.llm_inference_active:
            raise LlmSwitchConflictError("LLM inference is active.")

        if self._state.llm_switch_active:
            raise LlmSwitchConflictError("LLM switch is already active.")

        target = self._state.get_llm(key)
        if target is None:
            raise UnknownLlmError(f"Unknown LLM: '{key}'.")

        current = self._state.current_llm
        if target.key == current.key:
            return f"'{key}' already active."

        self._state.begin_llm_switch()
        try:
            think_support = await self._runtime.get_think_support(target)
            if not self._state.set_current_llm(target.key):
                raise RuntimeError(
                    f"Failed to select configured LLM '{target.key}'."
                )
            self._state.think_support = think_support
            return f"'{target.key}' ({target.model}) activated."
        finally:
            self._state.end_llm_switch()

    async def execute(
        self,
        payload: str,
        context: CommandContext | None = None,
    ) -> str:
        del context
        key = payload.strip()
        try:
            return await self.switch(key)
        except (
            LlmSwitchConflictError,
            UnknownLlmError,
        ) as exc:
            return str(exc)
