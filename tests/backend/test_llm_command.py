import pytest

from avalon.backend.commands.llm_set import LlmCommand
from avalon.backend.config import LlmConfig


MODELS = (
    LlmConfig(key="default", base_url="http://notebook:11434", model="test:default", num_ctx=32768, tool_support=True),
    LlmConfig(key="optional", base_url="http://server:11434", model="test:optional", num_ctx=16384, tool_support=False),
)


class FakeState:
    def __init__(self) -> None:
        self.current_llm = MODELS[0]
        self.llm_inference_active = False
        self.llm_switch_active = False

    def begin_llm_switch(self) -> None:
        if self.llm_switch_active:
            raise RuntimeError("LLM switch is already active.")
        if self.llm_inference_active:
            raise RuntimeError("LLM inference is active.")
        self.llm_switch_active = True

    def end_llm_switch(self) -> None:
        self.llm_switch_active = False

    def set_current_llm(self, key: str) -> bool:
        llm = self.get_llm(key)
        if llm is None:
            return False

        self.current_llm = llm
        return True

    def get_llm(self, key: str):
        return next((llm for llm in MODELS if llm.key == key), None)

    @property
    def llms(self):
        return MODELS


class FakeRuntime:
    async def get_think_support(self, model):
        return model.key == "optional"


def optional_llm():
    return MODELS[1]


def test_llm_command_help_uses_configured_llms_without_state_change() -> None:
    state = FakeState()
    command = LlmCommand(state, FakeRuntime())  # type: ignore[arg-type]
    selected = state.current_llm

    help_text = command.get_help()

    assert "/llm set <llm>" in help_text
    assert "Changes the active LLM." in help_text
    assert "default" in help_text
    assert "optional" in help_text
    assert state.current_llm is selected


def test_llm_command_help_handles_empty_llm_catalog() -> None:
    class EmptyLlmState(FakeState):
        @property
        def llms(self):
            return ()

    command = LlmCommand(EmptyLlmState(), FakeRuntime())  # type: ignore[arg-type]

    assert "Available LLMs:\n  (none)" in command.get_help()


@pytest.mark.asyncio
async def test_llm_command_rejects_unknown_key() -> None:
    state = FakeState()
    runtime = FakeRuntime()
    command = LlmCommand(state, runtime)  # type: ignore[arg-type]

    response = await command.execute("missing")

    assert response == "Unknown LLM: 'missing'."
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_llm_command_rejects_switch_during_inference() -> None:
    state = FakeState()
    runtime = FakeRuntime()
    state.llm_inference_active = True
    command = LlmCommand(state, runtime)  # type: ignore[arg-type]

    response = await command.execute(optional_llm().key)

    assert response == "LLM inference is active."
    assert state.current_llm.key == "default"


@pytest.mark.asyncio
async def test_llm_command_same_key_is_successful_noop() -> None:
    state = FakeState()
    runtime = FakeRuntime()
    command = LlmCommand(state, runtime)  # type: ignore[arg-type]

    response = await command.execute("default")

    assert response == "'default' already active."


@pytest.mark.asyncio
async def test_llm_command_switches_model() -> None:
    state = FakeState()
    runtime = FakeRuntime()
    target = optional_llm()
    command = LlmCommand(state, runtime)  # type: ignore[arg-type]

    response = await command.execute(target.key)

    assert response == f"'{target.key}' ({target.model}) activated."
    assert state.current_llm is target
    assert state.think_support is True
    assert state.llm_switch_active is False


@pytest.mark.asyncio
async def test_failed_capability_lookup_preserves_active_model() -> None:
    class FailingRuntime:
        async def get_think_support(self, model):
            raise RuntimeError("show failed")

    state = FakeState()
    state.think_support = True
    with pytest.raises(RuntimeError, match="show failed"):
        await LlmCommand(state, FailingRuntime()).switch("optional")
    assert state.current_llm is MODELS[0]
    assert state.think_support is True
    assert state.llm_switch_active is False
