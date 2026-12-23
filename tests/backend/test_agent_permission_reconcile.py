from pathlib import Path
from datetime import datetime, timedelta
import asyncio

import pytest
from sqlalchemy import select

from avalon.backend.agents_config import AgentsConfig
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent, PermissionCatalog, PermissionSet


def _companion() -> dict:
    return {
        "audio": {"voice": "test", "greeting": "greeting.wav"},
        "images": {
            "default": "default.png", "portrait": "portrait.png",
            "animations": [
                {"key": key, "category": "state", "sprite-set": f"{key}.png", "sprites": [[0, 0, 1, 1]]}
                for key in ("listening", "speaking", "thinking")
            ],
        },
    }


def _config(permissions: list[dict]) -> AgentsConfig:
    return AgentsConfig.model_validate(
        {"agents": [{"name": "Hedwig", "key": "podcast", **_companion(), "persona": "P", "instructions": "I", "permissions": permissions}]}
    )


def _permission(context="web", key="search", scope=None, expiry=7200) -> dict:
    return {
        "permission_catalog": {"context": context, "key": key},
        "permission_set": {
            "scope": [] if scope is None else scope,
            "validity_type": "duration",
            "default_expiry": expiry,
        },
    }


@pytest.fixture
def repository(tmp_path: Path):
    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    try:
        yield AuthorizationRepository(create_session_factory(engine)), create_session_factory(engine)
    finally:
        engine.dispose()


def _permissions(session_factory):
    with session_factory() as session:
        return list(session.scalars(select(PermissionSet).order_by(PermissionSet.id)))


def test_reconcile_creates_catalog_and_permission_set(repository) -> None:
    repo, session_factory = repository
    repo.reconcile_agents_permissions(_config([_permission()]))

    permissions = _permissions(session_factory)
    assert len(permissions) == 1
    assert permissions[0].is_active is True
    with session_factory() as session:
        assert session.scalar(select(PermissionCatalog).where(PermissionCatalog.context == "web"))
        assert session.scalar(select(Agent).where(Agent.key == "podcast"))


def test_web_capabilities_share_reconciled_permission_and_grant(tmp_path, monkeypatch) -> None:
    from avalon.backend.authorization.exceptions import PermissionDenied
    from avalon.backend.mcp.security import current_agent_id, current_non_interactive
    from avalon.backend.mcp.server import create_mcp_server
    import avalon.backend.mcp.server as mcp_server_module

    path = tmp_path / "avalon.sqlite"
    run_migrations(path)
    engine = create_database_engine(path)
    repository = AuthorizationRepository(create_session_factory(engine))
    repository.reconcile_agents_permissions(_config([
        _permission(scope=["duckduckgo.com"]), _permission(key="get_content")
    ]))
    repository.reconcile_agents_permissions(_config([_permission()]))
    agent_id = repository.get_agent_by_key("podcast").id
    permission = repository.get_permission_set(agent_id, "web", "search")

    class Search:
        async def search(self, keywords, mode, timelimit, unseen, max_results, region):
            return [{"title": keywords, "url": "https://example.test", "snippet": "Found"}]

    class Content:
        async def get_content(self, url):
            return {"url": url, "content": "Article", "truncated": False}

    monkeypatch.setattr(mcp_server_module, "create_database_engine", lambda: create_database_engine(path))
    server = create_mcp_server(web_search_service=Search(), web_content_service=Content())
    agent_token = current_agent_id.set(agent_id)
    interactive_token = current_non_interactive.set(True)
    try:
        for name, arguments in (("web.serp_search", {"keywords": "Avalon"}),
                                ("web.httpx_fetch", {"url": "https://example.test"})):
            with pytest.raises(PermissionDenied):
                asyncio.run(server.call_tool(name, arguments))
        now = datetime.now()
        repository.create_grant(permission.id, now - timedelta(seconds=1), now + timedelta(hours=1), None)
        search = asyncio.run(server.call_tool("web.serp_search", {"keywords": "Avalon"}))
        content = asyncio.run(server.call_tool("web.httpx_fetch", {"url": "https://example.test"}))
        assert search.structured_content["result"][0]["title"] == "Avalon"
        assert content.structured_content["content"] == "Article"
        assert repository.get_permission_set(agent_id, "web", "get_content") is None
    finally:
        current_non_interactive.reset(interactive_token)
        current_agent_id.reset(agent_token)
        engine.dispose()


def test_reconcile_updates_in_place_and_is_idempotent(repository) -> None:
    repo, session_factory = repository
    initial = _config([_permission(scope=[{"source": "a", "destination": "b"}])])
    repo.reconcile_agents_permissions(initial)
    permission_id = _permissions(session_factory)[0].id

    updated = _config([_permission(scope=[{"destination": "b", "source": "a"}], expiry=3600)])
    repo.reconcile_agents_permissions(updated)
    repo.reconcile_agents_permissions(updated)

    permissions = _permissions(session_factory)
    assert [(permission.id, permission.default_expiry, permission.scope) for permission in permissions] == [
        (permission_id, 3600, '[{"destination":"b","source":"a"}]')
    ]


def test_reconcile_keeps_distinct_scopes_for_the_same_catalog(repository) -> None:
    repo, session_factory = repository
    repo.reconcile_agents_permissions(
        _config([_permission(scope=["one"]), _permission(scope=["two"])])
    )

    assert [permission.scope for permission in _permissions(session_factory)] == [
        '["one"]',
        '["two"]',
    ]


def test_reconcile_deactivates_removed_and_reactivates_restored_permission(repository) -> None:
    repo, session_factory = repository
    configured = _config([_permission()])
    repo.reconcile_agents_permissions(configured)
    repo.reconcile_agents_permissions(_config([]))
    assert _permissions(session_factory)[0].is_active is False

    repo.reconcile_agents_permissions(configured)
    permissions = _permissions(session_factory)
    assert len(permissions) == 1
    assert permissions[0].is_active is True


def test_reconcile_rolls_back_every_change_after_a_failure(repository, monkeypatch) -> None:
    repo, session_factory = repository
    original = repo._reconcile_agent

    def fail_after_first_agent(session, agent):
        original(session, agent)
        raise RuntimeError("database step failed")

    monkeypatch.setattr(repo, "_reconcile_agent", fail_after_first_agent)

    with pytest.raises(RuntimeError, match="database step failed"):
        repo.reconcile_agents_permissions(_config([_permission()]))

    with session_factory() as session:
        assert session.scalars(select(PermissionCatalog)).all() == []
        agents = list(session.scalars(select(Agent)))
        assert [(agent.key, agent.name) for agent in agents] == [
            ("default", "Default Agent")
        ]
        assert session.scalars(select(PermissionSet)).all() == []


def test_reconcile_persists_and_updates_agent_name(repository) -> None:
    repo, session_factory = repository
    config_v1 = AgentsConfig.model_validate(
        {"agents": [{"name": "Hedwig", "key": "podcast", **_companion(), "persona": "P", "instructions": "I", "permissions": []}]}
    )
    repo.reconcile_agents_permissions(config_v1)

    with session_factory() as session:
        agent = session.scalar(select(Agent).where(Agent.key == "podcast"))
        assert agent.name == "Hedwig"

    config_v2 = AgentsConfig.model_validate(
        {"agents": [{"name": "Hedwig Updated", "key": "podcast", **_companion(), "persona": "P", "instructions": "I", "permissions": []}]}
    )
    repo.reconcile_agents_permissions(config_v2)

    with session_factory() as session:
        agent = session.scalar(select(Agent).where(Agent.key == "podcast"))
        assert agent.name == "Hedwig Updated"
