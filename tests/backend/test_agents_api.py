"""Tests for GET /api/v1/agents API endpoint."""

import asyncio
from types import SimpleNamespace
from pathlib import Path

from httpx import ASGITransport, AsyncClient
import pytest

import avalon.backend.api.routes.agents as agents_route
from avalon.backend.api.routes.chats import get_chat_repository
from avalon.backend.main import create_app
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent


@pytest.fixture(autouse=True)
def configured_agents(monkeypatch):
    monkeypatch.setattr(agents_route, "get_avalon_state", lambda: SimpleNamespace(
        get_agent=lambda key: SimpleNamespace(persona=f"persona {key}", instructions=f"instructions {key}", audio=None)
    ))


class FakeChatRepository:
    def __init__(self, agents: list[Agent]) -> None:
        self._agents = agents

    def list_agents(self) -> list[Agent]:
        return self._agents


def test_list_agents_endpoint_returns_all_agents_with_portrait_urls() -> None:
    fake_agents = [
        Agent(id=1, key="default", name="Default Agent", icon="🤖"),
        Agent(id=2, key="hedwig", name="Hedwig", icon="🦉"),
        Agent(id=3, key="coder", name="Coder Agent", icon="💻"),
    ]

    async def run_test():
        application = create_app()
        application.dependency_overrides[get_chat_repository] = lambda: FakeChatRepository(fake_agents)
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/agents")
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 3
            assert data == [
                {
                    "id": 1,
                    "key": "default",
                    "name": "Default Agent",
                    "icon": "🤖",
                    "portrait_url": "/api/v1/assets/portraits/agents/default",
                    "persona": "persona default",
                    "instructions": "instructions default",
                    "voice": "default",
                },
                {
                    "id": 2,
                    "key": "hedwig",
                    "name": "Hedwig",
                    "icon": "🦉",
                    "portrait_url": "/api/v1/assets/portraits/agents/hedwig",
                    "persona": "persona hedwig",
                    "instructions": "instructions hedwig",
                    "voice": "default",
                },
                {
                    "id": 3,
                    "key": "coder",
                    "name": "Coder Agent",
                    "icon": "💻",
                    "portrait_url": "/api/v1/assets/portraits/agents/coder",
                    "persona": "persona coder",
                    "instructions": "instructions coder",
                    "voice": "default",
                },
            ]

    asyncio.run(run_test())


def test_list_agents_empty() -> None:
    async def run_test():
        application = create_app()
        application.dependency_overrides[get_chat_repository] = lambda: FakeChatRepository([])
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/agents")
            assert response.status_code == 200
            assert response.json() == []

    asyncio.run(run_test())


def test_list_agents_with_persisted_database(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(agents_route, "get_avalon_state", lambda: SimpleNamespace(
        get_agent=lambda key: None if key == "historic" else SimpleNamespace(
            persona=f"persona {key}", instructions=f"instructions {key}", audio=None
        )
    ))
    db_path = tmp_path / "avalon.sqlite"
    run_migrations(db_path)
    engine = create_database_engine(db_path)
    factory = create_session_factory(engine)

    with factory() as session:
        session.add_all(
            [
                Agent(key="hedwig", name="Hedwig", icon="🦉"),
                Agent(key="mai_ling", name="Mai-Ling", icon="🌸"),
                Agent(key="historic", name="Historic Agent", icon=""),
            ]
        )
        session.commit()

    async def run_test():
        application = create_app()
        repo = ChatRepository(factory)
        application.dependency_overrides[get_chat_repository] = lambda: repo
        transport = ASGITransport(app=application)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/agents")
            assert response.status_code == 200
            data = response.json()
            # Default agent from migration + hedwig + mai_ling
            keys = [a["key"] for a in data]
            assert "default" in keys
            assert "hedwig" in keys
            assert "mai_ling" in keys
            assert "historic" not in keys
            for item in data:
                assert item["portrait_url"] == f"/api/v1/assets/portraits/agents/{item['key']}"
                assert "id" in item
                assert "name" in item
                assert "icon" in item

    try:
        asyncio.run(run_test())
        assert ChatRepository(factory).get_agent_by_key("historic") is not None
    finally:
        engine.dispose()
