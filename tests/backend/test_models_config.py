from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from avalon.backend.config import settings
import avalon.backend.models_config as models_config_module
from avalon.backend.models_config import ModelsConfig, get_models_config, initialize_models_config, load_models_config


def write_models(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def valid_models() -> str:
    return (
        "ollama_servers:\n"
        "- key: notebook\n"
        "  base_url: http://192.168.178.60:11434\n"
        "  models:\n"
        "  - key: default\n"
        "    model: test:default\n"
        "    num_ctx: 32768\n"
        "    tool_support: true\n"
        "    long_term_memory: true\n"
        "    visible: true\n"
        "- key: server\n"
        "  base_url: http://server:11434\n"
        "  models:\n"
        "  - key: qwen\n"
        "    model: test:qwen\n"
        "    num_ctx: 16384\n"
        "    tool_support: true\n"
        "    long_term_memory: false\n"
        "    visible: false\n"
    )


def test_loads_valid_models_and_tool_support(tmp_path: Path) -> None:
    config = load_models_config(write_models(tmp_path / "models.yaml", valid_models()))
    assert config.llm_models[0].key == "default"
    assert config.llm_models[0].base_url == "http://192.168.178.60:11434"
    assert config.llm_models[0].model == "test:default"
    assert config.llm_models[0].num_ctx == 32768
    assert config.llm_models[0].tool_support is True
    assert config.ollama_servers[0].models[0].long_term_memory is True
    assert config.llm_models[1].key == "qwen"
    assert config.llm_models[0].visible is True
    assert config.llm_models[1].visible is False
    assert config.model_by_key("qwen").visible is False
    assert config.llm_models[1].base_url == "http://server:11434"
    assert config.ollama_servers[1].models[0].long_term_memory is False


def test_missing_file_is_fatal(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_models_config(tmp_path / "missing.yaml")


@pytest.mark.parametrize("content", ["ollama_servers: [", "ollama_servers: []", "ollama_servers:\n- key: notebook\n  models: []", "ollama_servers:\n- key: notebook\n  base_url: http://localhost\n  models:\n  - key: default\n    model: x\n    num_ctx: 1\n    tool_support: true", "ollama_servers:\n- key: notebook\n  base_url: http://localhost\n  models:\n  - key: default\n    model: x\n    num_ctx: 1\n    tool_support: true\n    long_term_memory: true\n    visible: true\n  - key: default\n    model: y\n    num_ctx: 1\n    tool_support: false\n    long_term_memory: false\n    visible: true", "ollama_servers:\n- key: notebook\n  base_url: http://localhost\n  models:\n  - key: other\n    model: x\n    num_ctx: 1\n    tool_support: true\n    long_term_memory: true\n    visible: true", "models:\n- key: default\n  model: x\n  num_ctx: 1\n  tool_support: true\n  long_term_memory: true"])
def test_rejects_invalid_models_config(tmp_path: Path, content: str) -> None:
    with pytest.raises((ValidationError, yaml.YAMLError)):
        load_models_config(write_models(tmp_path / "models.yaml", content))


def test_model_flags_must_be_boolean() -> None:
    with pytest.raises(ValidationError):
        ModelsConfig.model_validate({"ollama_servers": [{"key": "notebook", "base_url": "http://localhost", "models": [{"key": "default", "model": "x", "num_ctx": 1, "tool_support": "true", "long_term_memory": True, "visible": True}]}]})


@pytest.mark.parametrize("value", [None, "true", 1])
def test_visible_is_required_and_strict_boolean(value) -> None:
    data = yaml.safe_load(valid_models())
    model = data["ollama_servers"][0]["models"][0]
    if value is None:
        del model["visible"]
    else:
        model["visible"] = value
    with pytest.raises(ValidationError, match="visible"):
        ModelsConfig.model_validate(data)


def test_rejects_duplicate_model_keys_across_servers() -> None:
    with pytest.raises(ValidationError, match="Model keys must be unique"):
        ModelsConfig.model_validate(
            {
                "ollama_servers": [
                    {"key": "notebook", "base_url": "http://notebook", "models": [{"key": "default", "model": "a", "num_ctx": 1, "tool_support": True, "long_term_memory": False, "visible": True}]},
                    {"key": "server", "base_url": "http://server", "models": [{"key": "default", "model": "b", "num_ctx": 1, "tool_support": True, "long_term_memory": False, "visible": True}]},
                ]
            }
        )


def test_initialize_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models_config_module, "_models_config", None)
    first = write_models(tmp_path / "first.yaml", valid_models())
    second = write_models(tmp_path / "second.yaml", valid_models().replace("test:default", "test:second"))
    initialized = initialize_models_config(first)
    assert initialize_models_config(second) is initialized
    assert get_models_config() is initialized
