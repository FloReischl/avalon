import logging

from app.runtime.ollama import OllamaRuntime
from app.state import AvalonState

from .base import CommandContext



logger = logging.getLogger(__name__)


class LlmSwitchConflictError(RuntimeError):
    """Raised when the runtime cannot accept a model switch right now."""


class UnknownLlmError(ValueError):
    """Raised when a configured LLM key cannot be found."""


class UnavailableLlmError(ValueError):
    """Raised when a configured LLM is not available in the runtime."""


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
            if not await self._runtime.model_exists(target.model):
                raise UnavailableLlmError(f"LLM '{key}' is unavailable.")

            await self._runtime.unload_model(current.model)

            try:
                await self._runtime.warm_up_model(target.model)
            except Exception as target_error:
                logger.exception(
                    "Failed to warm up target LLM '%s'",
                    target.key,
                )
                try:
                    await self._runtime.warm_up_model(current.model)
                except Exception as recovery_error:
                    logger.exception(
                        "Failed to recover previous LLM '%s'",
                        current.key,
                    )
                    raise SystemExit(
                        f"Failed to recover previous LLM '{current.key}'."
                    ) from recovery_error
                raise RuntimeError(
                    f"Failed to activate LLM '{target.key}'."
                ) from target_error

            if not self._state.set_current_llm(target.key):
                raise RuntimeError(
                    f"Failed to select configured LLM '{target.key}'."
                )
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
            UnavailableLlmError,
        ) as exc:
            return str(exc)
