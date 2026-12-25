"""Agent-specific companion assets with synthetic test data."""

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from avalon.backend.api.routes import assets


def test_assets_follow_requested_agent_and_unknown_agent_uses_default(tmp_path, monkeypatch):
    def make_agent(key):
        image = tmp_path / f"{key}.png"
        greeting = tmp_path / f"{key}.wav"
        sprite = tmp_path / f"{key}-sprite.png"
        image.write_bytes(f"image-{key}".encode())
        greeting.write_bytes(f"greeting-{key}".encode())
        sprite.write_bytes(f"sprite-{key}".encode())
        return SimpleNamespace(
            images=SimpleNamespace(default=image, animations=[SimpleNamespace(key="thinking", sprite_set=sprite)]),
            audio=SimpleNamespace(greeting=greeting),
        )

    agents = {key: make_agent(key) for key in ("default", "other")}
    monkeypatch.setattr(assets, "get_avalon_state", lambda: SimpleNamespace(get_agent=agents.get))
    async def verify():
        for key in ("default", "other", "missing"):
            expected = key if key in agents else "default"
            image = await assets.companion_image("standard", agent_key=key)
            sprite = await assets.companion_image("thinking", agent_key=key)
            greeting = await assets.companion_greeting_audio(agent_key=key)
            assert image.path.read_bytes() == f"image-{expected}".encode()
            assert sprite.path.read_bytes() == f"sprite-{expected}".encode()
            assert greeting.path.read_bytes() == f"greeting-{expected}".encode()
        with pytest.raises(HTTPException) as error:
            await assets.companion_image("unknown")
        assert error.value.status_code == 404

    asyncio.run(verify())
