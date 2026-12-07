import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

import avalon.backend.main as main_module
import avalon.backend.secrets_config as secrets_config_module
from avalon.backend.secrets_config import (
    get_secrets_config,
    initialize_secrets_config,
    load_secrets_config,
)


def _write_secrets(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_loads_valid_secrets_and_allows_additional_fields(tmp_path: Path) -> None:
    path = tmp_path / "secrets.json"
    _write_secrets(
        path,
        {
            "tavily": {"api-key": "tvly-dev-test", "extra": "allowed"},
            "future-secret": {"value": "allowed"},
        },
    )

    config = load_secrets_config(path)

    assert config.tavily.api_key == "tvly-dev-test"


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({}, "tavily"),
        ({"tavily": {}}, "api-key"),
        ({"tavily": {"api-key": ""}}, "api-key"),
        ({"tavily": {"api-key": "   "}}, "api-key"),
        ({"tavily": {"api-key": 1}}, "api-key"),
    ],
)
def test_rejects_invalid_required_secrets(
    tmp_path: Path,
    data: dict,
    field: str,
) -> None:
    path = tmp_path / "secrets.json"
    _write_secrets(path, data)

    with pytest.raises(ValueError, match=field):
        load_secrets_config(path)


def test_missing_secrets_file_is_fatal(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError, match=str(path)):
        load_secrets_config(path)


def test_unreadable_secrets_file_is_fatal(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "secrets.json"

    def fail_to_read(self: Path, *, encoding: str) -> str:
        raise PermissionError(f"Permission denied: {self}")

    monkeypatch.setattr(Path, "read_text", fail_to_read)

    with pytest.raises(PermissionError, match=str(path)):
        load_secrets_config(path)


def test_invalid_json_is_fatal_and_names_config_path(tmp_path: Path) -> None:
    path = tmp_path / "secrets.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(ValueError, match=f"{path}.*Invalid JSON|Invalid JSON.*{path}"):
        load_secrets_config(path)


def test_secrets_config_is_initialized_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "secrets.json"
    _write_secrets(path, {"tavily": {"api-key": "first-key"}})
    monkeypatch.setattr(secrets_config_module, "_secrets_config", None)

    first = initialize_secrets_config(path)
    path.write_text("{", encoding="utf-8")
    second = initialize_secrets_config(path)

    assert second is first
    assert get_secrets_config() is first


def test_startup_logs_invalid_secrets_without_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "secrets.json"
    api_key = "must-not-appear-in-logs"
    _write_secrets(path, {"tavily": {"api-key": [api_key]}})
    monkeypatch.setattr(
        main_module,
        "initialize_secrets_config",
        lambda: load_secrets_config(path),
    )

    @asynccontextmanager
    async def run():
        yield

    application = SimpleNamespace(
        state=SimpleNamespace(
            mcp=SimpleNamespace(session_manager=SimpleNamespace(run=run)),
        )
    )

    async def start() -> None:
        async with main_module.lifespan(application):
            pass

    with caplog.at_level(logging.ERROR, logger="avalon.backend.main"):
        with pytest.raises(ValueError, match="api-key"):
            asyncio.run(start())

    assert api_key not in caplog.text
