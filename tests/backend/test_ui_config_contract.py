"""Frontend configuration endpoints using synthetic agents."""
import asyncio
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from avalon.backend.agents_config import AgentConfig
from avalon.backend.api.routes import ui
from avalon.backend.api.routes.chats import get_authorization_repository
from avalon.backend.mcp.security import agent_from_authorization


def agent(key):
    return AgentConfig.model_validate({
        "name": key, "key": key, "persona": "private persona", "instructions": "private instructions",
        "audio": {"voice": "test", "greeting": "greeting.wav"},
        "images": {"default": "default.png", "portrait": "portrait.png", "animations": [
            {"key": animation, "category": "custom" if animation == "wave" else "state", "sprite-set": f"{animation}.png", "sprites": [[0, 0, 10, 20]]}
            for animation in ("listening", "speaking", "thinking", "wave")
        ]},
    })


class Repository:
    def get_agent_by_key(self, key):
        return SimpleNamespace(id={"default": 1, "other": 2}[key]) if key in ("default", "other") else None

    def get_agent_by_id(self, agent_id):
        return SimpleNamespace(id=1) if agent_id == 1 else None


@pytest.fixture
def application(monkeypatch):
    agents = {key: agent(key) for key in ("default", "other")}
    state = SimpleNamespace(get_agent=agents.get, user_config=SimpleNamespace(name="Example", chat=SimpleNamespace(agent_key="other")))
    monkeypatch.setattr(ui, "get_avalon_state", lambda: state)
    monkeypatch.setattr(ui, "get_user_settings", lambda: SimpleNamespace(companion_zoom=1.0))
    app = FastAPI()
    app.include_router(ui.router, prefix="/api/v1")
    async def repository():
        return Repository()
    app.dependency_overrides[get_authorization_repository] = repository
    return app


def test_ui_config_uses_requested_agent_and_exposes_only_ui_data(application):
    async def verify():
        async with AsyncClient(transport=ASGITransport(app=application), base_url="http://test") as client:
            responses = [await client.get("/api/v1/ui/config", params={"agent_key": key}) for key in ("default", "other", "missing")]
            assert all(response.status_code == 200 for response in responses)
            default, other, missing = [response.json() for response in responses]
            assert agent_from_authorization(f"Bearer {default['agentBearerToken']}") == 2
            assert all(config["defaultAgentKey"] == "other" for config in (default, other, missing))
            assert "private persona" not in responses[0].text
            assert "private instructions" not in responses[0].text
            for config, key in ((default, "default"), (other, "other"), (missing, "default")):
                companion = config["companion"]
                urls = [companion["standard"]["url"], companion["greetingAudioUrl"]] + [a["spriteSetUrl"] for a in companion["animations"]]
                for url in urls:
                    assert parse_qs(urlsplit(url).query)["agent_key"] == [key]
                assert any(a["category"] == "custom" for a in companion["animations"])
            assert default["companion"]["standard"]["url"] == missing["companion"]["standard"]["url"]
            assert default["companion"]["standard"]["url"] != other["companion"]["standard"]["url"]
    asyncio.run(verify())


def test_ui_agent_token_is_unauthenticated_and_bound_to_requested_agent(application):
    async def verify():
        async with AsyncClient(transport=ASGITransport(app=application), base_url="http://test") as client:
            for params in ({"agent_id": 1}, {"agent_key": "default"}):
                response = await client.get("/api/v1/ui/token", params=params)
                assert response.status_code == 200
                assert agent_from_authorization(f"Bearer {response.json()['agentBearerToken']}") == 1
            for params, status in (({}, 400), ({"agent_id": 0}, 400), ({"agent_key": "unknown"}, 404), ({"agent_id": 999}, 404)):
                assert (await client.get("/api/v1/ui/token", params=params)).status_code == status
    asyncio.run(verify())
