from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

import avalon.backend.agents_config as agents_config_module
from avalon.backend.agents_config import (
    PROJECT_ROOT,
    get_agents_config,
    initialize_agents_config,
    load_agents_config,
)


def companion(portrait: str = "assets/portrait.png") -> dict:
    return {
        "audio": {"voice": "voice", "greeting": "assets/greeting.wav"},
        "images": {
            "default": "assets/default.png",
            "portrait": portrait,
            "animations": [
                {"key": key, "category": "state", "sprite-set": f"assets/{key}.png", "sprites": [[0, 0, 10, 10]]}
                for key in ("listening", "speaking", "thinking")
            ],
        },
    }


def test_load_agents_config_canonicalizes_nested_scope_key_order(tmp_path: Path) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "podcast",
                        **companion("assets/hedwig.png"),
                        "persona": "Persona",
                        "instructions": "Instructions",
                        "permissions": [
                            {
                                "permission_catalog": {"context": "file", "key": "copy"},
                                "permission_set": {
                                    "scope": [{"destination": "b", "source": "a"}],
                                    "validity_type": "duration",
                                    "default_expiry": 7200,
                                },
                            }
                        ],
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    config = load_agents_config(path)

    assert config.agents[0].permissions[0].permission_set.canonical_scope == (
        '[{"destination":"b","source":"a"}]'
    )
    assert config.agents[0].images.portrait == (PROJECT_ROOT / "assets" / "hedwig.png").resolve()


def test_duplicate_agent_permission_identity_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "agents.yaml"
    permission = {
        "permission_catalog": {"context": "web", "key": "search"},
        "permission_set": {
            "scope": [], "validity_type": "duration", "default_expiry": 1
        },
    }
    path.write_text(
        yaml.safe_dump(
            {"agents": [{"name": "A", "key": "a", **companion("/assets/a.png"), "persona": "P", "instructions": "I", "permissions": [permission, permission]}]},
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="Permission identities must be unique"):
        load_agents_config(path)


@pytest.mark.parametrize("invalid_name", [None, "", "   "])
def test_agent_config_rejects_missing_null_or_empty_name(tmp_path: Path, invalid_name) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": invalid_name,
                        "key": "podcast",
                        **companion("assets/hedwig.png"),
                        "persona": "P",
                        "instructions": "I",
                        "permissions": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        load_agents_config(path)


def test_agent_missing_portrait_is_fatal(tmp_path: Path) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "podcast",
                        **{**companion(), "images": {k: v for k, v in companion()["images"].items() if k != "portrait"}},
                        "persona": "P",
                        "instructions": "I",
                        "permissions": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="portrait"):
        load_agents_config(path)


def test_agent_portrait_expands_tilde_and_normalizes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "fake_home"
    monkeypatch.setenv("HOME", str(fake_home))

    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "podcast",
                        **companion("~/agents/../agents/hedwig.png"),
                        "persona": "P",
                        "instructions": "I",
                        "permissions": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    config = load_agents_config(path)
    assert config.agents[0].images.portrait == (fake_home / "agents" / "hedwig.png").resolve()


def runtime_companion(tmp_path: Path) -> dict:
    data = companion(str(tmp_path / "portrait.png"))
    data["audio"]["voice"] = "default"
    data["images"]["default"] = str(tmp_path / "default.png")
    for animation in data["images"]["animations"]:
        animation["sprite-set"] = str(tmp_path / (animation["key"] + ".png"))
    for file in [data["images"]["default"], *(item["sprite-set"] for item in data["images"]["animations"])]:
        Path(file).write_bytes(b"image")
    return data


def test_initialization_rejects_unknown_voice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = {"name": "Test", "key": "default", "persona": "P", "instructions": "I", **runtime_companion(tmp_path)}
    data["audio"]["voice"] = "unknown"
    path = tmp_path / "agents.yaml"
    path.write_text(yaml.safe_dump({"agents": [data]}), encoding="utf-8")
    monkeypatch.setattr(agents_config_module, "_agents_config", None)
    with pytest.raises(ValueError, match="Unknown voice 'unknown'.*default"):
        initialize_agents_config(path)


@pytest.mark.parametrize("failure", ["missing_default", "missing_image"])
def test_initialization_rejects_missing_default_or_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    data = {"name": "Test", "key": "default", "persona": "P", "instructions": "I", **runtime_companion(tmp_path)}
    if failure == "missing_default":
        data["key"] = "other"
    else:
        Path(data["images"]["default"]).unlink()
    path = tmp_path / "agents.yaml"
    path.write_text(yaml.safe_dump({"agents": [data]}), encoding="utf-8")
    monkeypatch.setattr(agents_config_module, "_agents_config", None)
    with pytest.raises(ValueError):
        initialize_agents_config(path)


def test_agents_config_is_initialized_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "default",
                        **runtime_companion(tmp_path),
                        "persona": "P",
                        "instructions": "I",
                        "permissions": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(agents_config_module, "_agents_config", None)

    first = initialize_agents_config(path)
    path.write_text("invalid: [", encoding="utf-8")
    second = initialize_agents_config(path)

    assert second is first


def test_get_agents_config_raises_when_uninitialized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(agents_config_module, "_agents_config", None)

    with pytest.raises(RuntimeError, match="Agent configuration has not been initialized"):
        get_agents_config()


def test_get_agents_config_returns_initialized_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "default",
                        **runtime_companion(tmp_path),
                        "persona": "P",
                        "instructions": "I",
                        "permissions": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(agents_config_module, "_agents_config", None)

    initialized = initialize_agents_config(path)
    assert get_agents_config() is initialized


def test_load_agents_config_converts_birthdates(tmp_path: Path, monkeypatch, caplog) -> None:
    from datetime import date

    monkeypatch.setenv("LC_ALL", "C")
    today = date.today()
    birthdate = date(1977, 10, 12)
    age = today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))
    local_birthdate = birthdate.strftime("%m/%d/%y")
    instructions = [
        "Before <birthdate>1977-10-12</birthdate> after",
        f"<birthdate>{local_birthdate}</birthdate>",
        "<birthdate>invalid</birthdate>",
        "No birthdate",
    ]
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump({"agents": [
            {
                "name": f"Agent {index}",
                "key": f"agent-{index}",
                **companion("assets/hedwig.png"),
                "persona": "Persona",
                "instructions": instruction,
            }
            for index, instruction in enumerate(instructions)
        ]}),
        encoding="utf-8",
    )
    original = path.read_text(encoding="utf-8")

    config = load_agents_config(path)

    assert [agent.instructions for agent in config.agents] == [
        f"Before <age>{age}</age> after",
        f"<age>{age}</age>",
        instructions[2],
        instructions[3],
    ]
    assert "Invalid birthdate 'invalid'" in caplog.text
    assert path.read_text(encoding="utf-8") == original
