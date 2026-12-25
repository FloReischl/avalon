"""Contract tests for portrait asset delivery and fallback handling."""

import asyncio
import logging
from pathlib import Path
from unittest.mock import MagicMock

from httpx import ASGITransport, AsyncClient
import pytest

from avalon.backend.api.routes import assets as assets_route_module
import avalon.backend.user_config as user_config_module
import avalon.backend.user_settings as user_settings_module
from avalon.backend.main import create_app
from avalon.backend.agents_config import AgentConfig, AgentsConfig
from avalon.backend.user_settings import UserSettings


def _request(path: str):
    async def send_request():
        application = create_app()
        transport = ASGITransport(app=application)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get(path)

    return asyncio.run(send_request())


def companion(portrait: Path) -> dict:
    return {
        "audio": {"voice": "test", "greeting": "greeting.wav"},
        "images": {"default": "default.png", "portrait": portrait, "animations": [
            {"key": key, "category": "state", "sprite-set": f"{key}.png", "sprites": [[0, 0, 1, 1]]}
            for key in ("listening", "speaking", "thinking")
        ]},
    }


@pytest.fixture
def portrait_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Setup a controlled environment for testing portrait endpoints."""
    fallback_portrait = tmp_path / "unknown-portrait.png"
    fallback_portrait.write_bytes(b"FALLBACK_UNKNOWN_PORTRAIT")

    mock_user_config = MagicMock()
    mock_user_config.ui.unknown_agent_portrait = fallback_portrait
    monkeypatch.setattr(user_config_module, "_user_config", mock_user_config)

    user_portrait_file = tmp_path / "custom-user-portrait.png"
    user_portrait_file.write_bytes(b"USER_PORTRAIT_DATA")

    mock_user_settings = UserSettings(companion_zoom=1.0, user_portrait=user_portrait_file)
    monkeypatch.setattr(user_settings_module, "_user_settings", mock_user_settings)

    agent_portrait_file = tmp_path / "hedwig.png"
    agent_portrait_file.write_bytes(b"HEDWIG_PORTRAIT_DATA")

    agent_jpg_file = tmp_path / "photo.jpg"
    agent_jpg_file.write_bytes(b"PHOTO_PORTRAIT_DATA")

    agents = [
        AgentConfig(
            name="Hedwig",
            key="hedwig",
            **companion(agent_portrait_file),
            persona="P",
            instructions="I",
        ),
        AgentConfig(
            name="Photo Agent",
            key="photo_agent",
            **companion(agent_jpg_file),
            persona="P",
            instructions="I",
        ),
        AgentConfig(
            name="Missing Agent",
            key="missing_file_agent",
            **companion(tmp_path / "does-not-exist.png"),
            persona="P",
            instructions="I",
        ),
    ]
    agents_config = AgentsConfig(agents=agents)
    monkeypatch.setattr(assets_route_module, "get_agents_config", lambda: agents_config)

    return {
        "fallback": fallback_portrait,
        "user_portrait": user_portrait_file,
        "hedwig_portrait": agent_portrait_file,
        "photo_portrait": agent_jpg_file,
        "tmp_path": tmp_path,
    }


def test_user_portrait_serves_configured_file(portrait_environment) -> None:
    response = _request("/api/v1/assets/portraits/user")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content == b"USER_PORTRAIT_DATA"


def test_user_portrait_falls_back_when_file_missing(
    portrait_environment, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    non_existent = portrait_environment["tmp_path"] / "non-existent-user.png"
    mock_settings = UserSettings(companion_zoom=1.0, user_portrait=non_existent)
    monkeypatch.setattr(user_settings_module, "_user_settings", mock_settings)

    with caplog.at_level(logging.WARNING):
        response = _request("/api/v1/assets/portraits/user")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content == b"FALLBACK_UNKNOWN_PORTRAIT"
    assert "Portrait for user unavailable" in caplog.text


def test_user_portrait_falls_back_when_portrait_is_none(
    portrait_environment, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    mock_settings = UserSettings(companion_zoom=1.0, user_portrait=None)
    monkeypatch.setattr(user_settings_module, "_user_settings", mock_settings)

    with caplog.at_level(logging.WARNING):
        response = _request("/api/v1/assets/portraits/user")

    assert response.status_code == 200
    assert response.content == b"FALLBACK_UNKNOWN_PORTRAIT"
    assert "Portrait for user unavailable" in caplog.text


def test_agent_portrait_serves_configured_png(portrait_environment) -> None:
    response = _request("/api/v1/assets/portraits/agents/hedwig")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content == b"HEDWIG_PORTRAIT_DATA"


@pytest.mark.parametrize("cased_key", ["Hedwig", "HEDWIG", "hEdWiG"])
def test_agent_portrait_matching_is_case_insensitive(
    portrait_environment, cased_key: str
) -> None:
    response = _request(f"/api/v1/assets/portraits/agents/{cased_key}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content == b"HEDWIG_PORTRAIT_DATA"


def test_agent_portrait_serves_configured_jpeg(portrait_environment) -> None:
    response = _request("/api/v1/assets/portraits/agents/photo_agent")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/jpeg")
    assert response.content == b"PHOTO_PORTRAIT_DATA"


def test_agent_portrait_falls_back_for_unknown_agent(
    portrait_environment, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        response = _request("/api/v1/assets/portraits/agents/non_existent_key")

    assert response.status_code == 200
    assert response.content == b"FALLBACK_UNKNOWN_PORTRAIT"
    assert "Portrait for agent 'non_existent_key' unavailable" in caplog.text


def test_agent_portrait_falls_back_when_file_missing_on_disk(
    portrait_environment, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        response = _request("/api/v1/assets/portraits/agents/missing_file_agent")

    assert response.status_code == 200
    assert response.content == b"FALLBACK_UNKNOWN_PORTRAIT"
    assert "Portrait for agent 'missing_file_agent' unavailable" in caplog.text


def test_portraits_do_not_require_authorization_header(portrait_environment) -> None:
    user_res = _request("/api/v1/assets/portraits/user")
    assert user_res.status_code == 200

    agent_res = _request("/api/v1/assets/portraits/agents/hedwig")
    assert agent_res.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no" ])
