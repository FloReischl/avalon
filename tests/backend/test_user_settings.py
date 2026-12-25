from pathlib import Path
import pytest
import yaml

import avalon.backend.user_settings as user_settings_module
from avalon.backend.user_settings import (
    load_user_settings,
    save_user_settings,
    UserSettings,
)


def test_missing_file_uses_default_zoom(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings = load_user_settings(settings_path)
    assert settings.companion_zoom == 1.0


def test_missing_key_uses_default_zoom(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("other_setting: true\n", encoding="utf-8")

    settings = load_user_settings(settings_path)
    assert settings.companion_zoom == 1.0


def test_valid_saved_value_is_loaded(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("companion_zoom: 1.25\n", encoding="utf-8")

    settings = load_user_settings(settings_path)
    assert settings.companion_zoom == 1.25


def test_syntax_error_is_fatal(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("companion_zoom: [", encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        load_user_settings(settings_path)
    assert exc_info.value.code == 1


def test_wrong_type_is_fatal(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("companion_zoom: 'large'\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        load_user_settings(settings_path)
    assert exc_info.value.code == 1


def test_out_of_range_zoom_is_fatal(tmp_path: Path) -> None:
    for invalid_zoom in [0.4, 1.6, 2.0]:
        settings_path = tmp_path / "user-settings.yaml"
        settings_path.write_text(f"companion_zoom: {invalid_zoom}\n", encoding="utf-8")

        with pytest.raises(SystemExit) as exc_info:
            load_user_settings(settings_path)
        assert exc_info.value.code == 1


def test_zoom_change_is_persisted(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    save_user_settings(1.2, settings_path)

    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    assert data["companion_zoom"] == 1.2


def test_existing_other_user_settings_remain_intact_when_writing(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text(
        yaml.safe_dump({"other_key": "preserved", "companion_zoom": 1.0}),
        encoding="utf-8",
    )

    save_user_settings(1.4, settings_path)

    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    assert data["companion_zoom"] == 1.4
    assert data["other_key"] == "preserved"


def test_missing_user_portrait_falls_back_to_unknown_agent_portrait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fallback_portrait = tmp_path / "unknown-agent.png"
    fallback_portrait.write_bytes(b"portrait")

    from unittest.mock import MagicMock
    mock_config = MagicMock()
    mock_config.ui.unknown_agent_portrait = fallback_portrait

    import avalon.backend.user_config as user_config_mod
    monkeypatch.setattr(user_config_mod, "_user_config", mock_config)

    settings_path = tmp_path / "user-settings.yaml"
    settings = load_user_settings(settings_path)
    assert settings.user_portrait == fallback_portrait


def test_null_user_portrait_falls_back_to_unknown_agent_portrait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fallback_portrait = tmp_path / "unknown-agent.png"
    fallback_portrait.write_bytes(b"portrait")

    from unittest.mock import MagicMock
    mock_config = MagicMock()
    mock_config.ui.unknown_agent_portrait = fallback_portrait

    import avalon.backend.user_config as user_config_mod
    monkeypatch.setattr(user_config_mod, "_user_config", mock_config)

    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("companion_zoom: 1.0\nuser_portrait: null\n", encoding="utf-8")

    settings = load_user_settings(settings_path)
    assert settings.user_portrait == fallback_portrait


def test_explicit_user_portrait_is_loaded_and_normalized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "fake_home"
    monkeypatch.setenv("HOME", str(fake_home))

    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text(
        "companion_zoom: 1.0\nuser_portrait: ~/custom/../custom/portrait.png\n",
        encoding="utf-8",
    )

    settings = load_user_settings(settings_path)
    assert settings.user_portrait == (fake_home / "custom" / "portrait.png").resolve()


def test_invalid_user_portrait_type_is_fatal(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text(
        "companion_zoom: 1.0\nuser_portrait: [1, 2, 3]\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as exc_info:
        load_user_settings(settings_path)
    assert exc_info.value.code == 1


def test_save_user_settings_preserves_user_portrait(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text(
        yaml.safe_dump({"user_portrait": "/custom/path.png", "companion_zoom": 1.0}),
        encoding="utf-8",
    )

    settings = save_user_settings(1.3, settings_path)

    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    assert data["companion_zoom"] == 1.3
    assert data["user_portrait"] == "/custom/path.png"
    assert settings.user_portrait == Path("/custom/path.png").resolve()


def test_save_user_settings_updates_user_portrait_when_provided(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text(
        yaml.safe_dump({"user_portrait": "/old/path.png", "companion_zoom": 1.0}),
        encoding="utf-8",
    )

    new_portrait = tmp_path / "new-portrait.png"
    settings = save_user_settings(1.1, settings_path, user_portrait=new_portrait)

    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    assert data["companion_zoom"] == 1.1
    assert data["user_portrait"] == str(new_portrait)
    assert settings.user_portrait == new_portrait.resolve()


def test_saving_with_syntax_error_raises_error(tmp_path: Path) -> None:
    settings_path = tmp_path / "user-settings.yaml"
    settings_path.write_text("companion_zoom: [", encoding="utf-8")

    with pytest.raises(yaml.YAMLError):
        save_user_settings(1.2, settings_path)


def test_ui_settings_api_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    from httpx import ASGITransport, AsyncClient
    from avalon.backend.main import create_app

    settings_path = tmp_path / "user-settings.yaml"
    monkeypatch.setattr(user_settings_module, "USER_SETTINGS_PATH", settings_path)
    user_settings_module._user_settings = None

    async def run_test():
        application = create_app()
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.put(
                "/api/v1/ui/settings",
                json={"companionZoom": 1.35},
            )
            assert response.status_code == 200
            assert response.json() == {"status": "ok", "companion_zoom": 1.35}

            data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
            assert data["companion_zoom"] == 1.35

    asyncio.run(run_test())
