"""HTTP contracts for agent companion assets using temporary files."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from avalon.backend.api.routes import assets


@pytest.fixture
def environment(tmp_path, monkeypatch):
    agents = {}
    for key in ("default", "second"):
        image = tmp_path / f"{key}.png"
        greeting = tmp_path / f"{key}.wav"
        sprite = tmp_path / f"{key}-thinking.png"
        image.write_bytes(f"image-{key}".encode())
        greeting.write_bytes(f"greeting-{key}".encode())
        sprite.write_bytes(f"sprite-{key}".encode())
        agents[key] = SimpleNamespace(images=SimpleNamespace(default=image, animations=[SimpleNamespace(key="thinking", sprite_set=sprite)]), audio=SimpleNamespace(greeting=greeting))
    monkeypatch.setattr(assets, "get_avalon_state", lambda: SimpleNamespace(get_agent=agents.get))
    app = FastAPI()
    app.include_router(assets.router, prefix="/api/v1")
    return app, agents


def request(app, path, params=None):
    async def run():
        # A periodic timer works around a thread wakeup issue in the test environment.
        async def wake():
            while True:
                await asyncio.sleep(0.05)
        wakeup = asyncio.create_task(wake())
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                return await client.get(path, params=params)
        finally:
            wakeup.cancel()
    return asyncio.run(run())


@pytest.mark.parametrize("key", ["default", "second", "unknown"])
def test_image_and_greeting_follow_agent(environment, key):
    app, agents = environment
    expected = key if key in agents else "default"
    for path, content in (("images/standard", f"image-{expected}"), ("images/thinking", f"sprite-{expected}"), ("greeting", f"greeting-{expected}")):
        response = request(app, f"/api/v1/assets/companion/{path}", {"agent_key": key})
        assert response.status_code == 200
        assert response.content == content.encode()


def test_unknown_image_is_not_found(environment):
    app, _ = environment
    assert request(app, "/api/v1/assets/companion/images/unknown").status_code == 404


def test_old_avatar_asset_routes_are_not_available(environment):
    app, _ = environment
    assert request(app, "/api/v1/assets/avatar/images/standard").status_code == 404
    assert request(app, "/api/v1/assets/avatar/greeting").status_code == 404


def test_path_like_image_key_cannot_access_files(environment):
    app, _ = environment
    assert request(app, "/api/v1/assets/companion/images/%2e%2e%2fsecret").status_code == 404


def test_missing_greeting_returns_not_found(environment):
    app, agents = environment
    agents["default"].audio.greeting.unlink()
    assert request(app, "/api/v1/assets/companion/greeting").status_code == 404
