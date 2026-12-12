from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

import avalon.backend.user_config as user_config_module
from avalon.backend.user_config import initialize_user_config, load_user_config


def _valid_config(tmp_path: Path) -> tuple[dict, Path]:
    portrait_path = tmp_path / "unknown-portrait.png"
    portrait_path.write_bytes(b"portrait")

    data = {
        "name": "Frieda",
        "logging": {"file_path": str(tmp_path / "avalon.log")},
        "hosting": {"host": "192.168.1.25", "port": 9123},
        "chat": {"agent_key": "default"},
        "ui": {
            "unknown_agent_portrait": str(portrait_path),
        },
        "tts": {"faster_qwen3_tts": {"host": "127.0.0.1", "port": 8000}},
    }

    config_path_yaml = tmp_path / "config.yaml"
    return data, config_path_yaml


def _write_config(path: Path, data: dict) -> None:
    path.write_text(
        yaml.safe_dump(data, sort_keys=False),
        encoding="utf-8",
    )


def test_loads_and_normalizes_valid_user_config(tmp_path: Path) -> None:
    data, config_path = _valid_config(tmp_path)
    _write_config(config_path, data)

    config = load_user_config(config_path)

    assert config.name == "Frieda"
    assert config.logging.file_path == str(tmp_path / "avalon.log")
    assert config.hosting.host == "192.168.1.25"
    assert config.hosting.port == 9123
    assert config.hosting.base_url == "http://192.168.1.25:9123"
    assert config.chat.agent_key == "default"
    assert config.ui.unknown_agent_portrait == (tmp_path / "unknown-portrait.png").resolve()
    assert config.tts.faster_qwen3_tts.host == "127.0.0.1"
    assert config.tts.faster_qwen3_tts.port == 8000


@pytest.mark.parametrize("hosting", [None, {}, {"host": "", "port": 8095}, {"host": "127.0.0.1", "port": 0}, {"host": "127.0.0.1", "port": 65536}])
def test_invalid_hosting_is_fatal(tmp_path: Path, hosting: dict | None) -> None:
    data, config_path = _valid_config(tmp_path)
    if hosting is None:
        del data["hosting"]
    else:
        data["hosting"] = hosting
    _write_config(config_path, data)

    with pytest.raises(ValidationError, match="hosting"):
        load_user_config(config_path)


def test_missing_unknown_agent_portrait_is_fatal(tmp_path: Path) -> None:
    data, config_path = _valid_config(tmp_path)
    Path(data["ui"]["unknown_agent_portrait"]).unlink()
    _write_config(config_path, data)

    with pytest.raises(
        ValidationError,
        match="Unknown agent portrait file is missing",
    ):
        load_user_config(config_path)


def test_unknown_agent_portrait_directory_is_fatal(tmp_path: Path) -> None:
    data, config_path = _valid_config(tmp_path)
    portrait_dir = tmp_path / "portrait_dir"
    portrait_dir.mkdir()
    data["ui"]["unknown_agent_portrait"] = str(portrait_dir)
    _write_config(config_path, data)

    with pytest.raises(
        ValidationError,
        match="Unknown agent portrait file is missing",
    ):
        load_user_config(config_path)


def test_unknown_agent_portrait_expands_tilde_and_resolves_relative_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    portrait = fake_home / "portrait.png"
    portrait.write_bytes(b"portrait")
    monkeypatch.setenv("HOME", str(fake_home))

    data, config_path = _valid_config(tmp_path)
    data["ui"]["unknown_agent_portrait"] = "~/portrait.png"
    _write_config(config_path, data)

    config = load_user_config(config_path)
    assert config.ui.unknown_agent_portrait == portrait.resolve()


def test_mail_section_is_no_longer_accepted(tmp_path: Path) -> None:
    data, config_path = _valid_config(tmp_path)
    data["mail"] = {"google": {"account": "a@example.test"}}
    _write_config(config_path, data)

    with pytest.raises(ValidationError, match="mail"):
        load_user_config(config_path)


def test_missing_user_config_is_fatal(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_user_config(tmp_path / "missing.yaml")


def test_invalid_yaml_is_fatal(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("name: [", encoding="utf-8")

    with pytest.raises(yaml.YAMLError):
        load_user_config(config_path)


@pytest.mark.parametrize("value", [{}, {"host": "", "port": 8000}, {"host": "127.0.0.1", "port": 0}])
def test_invalid_tts_container_config_is_fatal(tmp_path: Path, value: dict) -> None:
    data, config_path = _valid_config(tmp_path)
    data["tts"]["faster_qwen3_tts"] = value
    _write_config(config_path, data)
    with pytest.raises(ValidationError, match="faster_qwen3_tts"):
        load_user_config(config_path)


def test_user_config_is_initialized_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data, config_path = _valid_config(tmp_path)
    _write_config(config_path, data)
    monkeypatch.setattr(user_config_module, "_user_config", None)

    first = initialize_user_config(config_path)
    config_path.write_text("invalid: [", encoding="utf-8")
    second = initialize_user_config(config_path)

    assert second is first
