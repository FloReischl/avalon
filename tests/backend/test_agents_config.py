from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.agents_config import PROJECT_ROOT, load_agents_config


def test_load_agents_config_canonicalizes_nested_scope_key_order(tmp_path: Path) -> None:
    path = tmp_path / "agents.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "agents": [
                    {
                        "name": "Hedwig",
                        "key": "podcast",
                        "portrait": "assets/hedwig.png",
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
    assert config.agents[0].portrait == (PROJECT_ROOT / "assets" / "hedwig.png").resolve()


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
            {"agents": [{"name": "A", "key": "a", "portrait": "/assets/a.png", "persona": "P", "instructions": "I", "permissions": [permission, permission]}]},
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
                        "portrait": "assets/hedwig.png",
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
                        "portrait": "~/agents/../agents/hedwig.png",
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
    assert config.agents[0].portrait == (fake_home / "agents" / "hedwig.png").resolve()
