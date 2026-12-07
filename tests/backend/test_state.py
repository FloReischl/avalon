from pathlib import Path

import pytest

from avalon.backend.models_config import ModelsConfig
from avalon.backend.state import AvalonState
from avalon.backend.avatars_config import load_avatars_config
from avalon.backend.user_config import load_user_config


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BLUEPRINT_CONFIG = (
    PROJECT_ROOT
    / "deploy"
    / "blueprints"
    / "user.flo"
    / "config.yaml"
)
BLUEPRINT_AVATARS_CONFIG = BLUEPRINT_CONFIG.with_name("avatars.yaml")


def config_with_second_avatar():
    avatars_config = load_avatars_config(BLUEPRINT_AVATARS_CONFIG)
    second_avatar = avatars_config.standard_avatar.model_copy(
        update={"key": "second"},
        deep=True,
    )
    return avatars_config.model_copy(
        update={
            "avatars": [
                avatars_config.standard_avatar,
                second_avatar,
            ]
        },
        deep=True,
    )


def models_config() -> ModelsConfig:
    return ModelsConfig.model_validate(
        {"ollama_servers": [
            {"key": "notebook", "base_url": "http://notebook:11434", "models": [
                {"key": "default", "model": "test:default", "num_ctx": 32768, "tool_support": True, "long_term_memory": True},
                {"key": "uncensored", "model": "test:optional", "num_ctx": 16384, "tool_support": False, "long_term_memory": False},
            ]}
        ]}
    )


def make_state(avatars_config=None) -> AvalonState:
    return AvalonState(
        load_user_config(BLUEPRINT_CONFIG),
        avatars_config or load_avatars_config(BLUEPRINT_AVATARS_CONFIG),
        models_config(),
    )


def test_avalon_state_starts_with_standard_avatar() -> None:
    config = load_user_config(BLUEPRINT_CONFIG)
    avatars_config = load_avatars_config(BLUEPRINT_AVATARS_CONFIG)

    state = AvalonState(config, avatars_config, models_config())

    assert state.user_config is config
    assert state.current_avatar is avatars_config.standard_avatar


def test_avalon_state_starts_with_default_llm() -> None:
    catalog = models_config()
    state = AvalonState(load_user_config(BLUEPRINT_CONFIG), load_avatars_config(BLUEPRINT_AVATARS_CONFIG), catalog)

    default = next(llm for llm in catalog.llm_models if llm.key == "default")

    assert state.current_llm == default
    assert state.llm_inference_active is False


def test_avalon_state_switches_current_llm() -> None:
    state = make_state()

    changed = state.set_current_llm("uncensored")

    assert changed is True
    assert state.current_llm.key == "uncensored"


def test_avalon_state_rejects_unknown_llm_without_state_change() -> None:
    state = make_state()
    selected = state.current_llm

    changed = state.set_current_llm("missing")

    assert changed is False
    assert state.current_llm is selected


def test_llm_lookup_is_case_sensitive() -> None:
    state = make_state()

    changed = state.set_current_llm("UNCENSORED")

    assert changed is False
    assert state.current_llm.key == "default"


def test_avalon_state_guards_llm_switch_state() -> None:
    state = make_state()

    state.begin_llm_switch()

    assert state.llm_switch_active is True

    state.end_llm_switch()

    assert state.llm_switch_active is False


def test_avalon_state_rejects_llm_switch_during_inference() -> None:
    state = make_state()

    state.begin_llm_inference()

    with pytest.raises(RuntimeError, match="LLM inference is active"):
        state.begin_llm_switch()

    state.end_llm_inference()


def test_avalon_state_tracks_concurrent_llm_inferences() -> None:
    state = make_state()

    state.begin_llm_inference()
    state.begin_llm_inference()

    assert state.llm_inference_active is True

    state.end_llm_inference()
    assert state.llm_inference_active is True

    state.end_llm_inference()
    assert state.llm_inference_active is False


def test_avalon_state_rejects_llm_inference_counter_underflow() -> None:
    state = make_state()

    with pytest.raises(RuntimeError, match="LLM inference counter underflow"):
        state.end_llm_inference()


def test_avalon_state_switches_current_avatar() -> None:
    state = make_state(config_with_second_avatar())

    changed = state.set_current_avatar("second")

    assert changed is True
    assert state.current_avatar.key == "second"


def test_avalon_state_rejects_unknown_avatar_without_state_change() -> None:
    state = make_state(config_with_second_avatar())

    assert state.set_current_avatar("second") is True
    selected = state.current_avatar

    changed = state.set_current_avatar("missing")

    assert changed is False
    assert state.current_avatar is selected


def test_avatar_lookup_is_case_sensitive() -> None:
    state = make_state(config_with_second_avatar())

    changed = state.set_current_avatar("SECOND")

    assert changed is False
    assert state.current_avatar.key == "standard"
