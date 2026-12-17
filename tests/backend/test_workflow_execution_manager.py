"""Tests for the local workflow execution debug helper."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from pathlib import Path
import sys

import pytest
from sqlalchemy import func, select


import avalon.workflows.execution_manager as manager_module
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.models import Agent, Chat, TechnicalMessage, WorkflowExecution
from avalon.workflows.execution_manager import WorkflowExecutionManager


@pytest.fixture
def local_execution_manager(monkeypatch, tmp_path: Path):
    database_path = tmp_path / "avalon.sqlite"
    run_migrations(database_path)
    engine = create_database_engine(database_path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        podcast = Agent(key="podcast", name="Hedy", icon="🦉")
        session.add(podcast)
        session.flush()
        default = session.scalar(select(Agent).where(Agent.key == "default"))
        assert default is not None
        session.add_all(
            [
                Chat(title="Debug chat", agent_id=podcast.id),
                Chat(title="Debug chat", agent_id=podcast.id),
                Chat(title="Other agent chat", agent_id=default.id),
            ]
        )

    monkeypatch.setattr(
        manager_module,
        "WORKFLOWS_CONFIG_PATH",
        Path("deploy/blueprints/user.flo/workflows.yaml"),
    )
    monkeypatch.setattr(manager_module, "create_database_engine", lambda: engine)
    try:
        yield WorkflowExecutionManager(SimpleNamespace(agent_key="podcast")), factory
    finally:
        engine.dispose()


def test_creates_persistent_execution_for_latest_matching_chat(
    local_execution_manager,
) -> None:
    manager, factory = local_execution_manager

    execution_id = manager.create_execution(
        "Debug chat", "create-podcast-list"
    )

    with factory() as session:
        execution = session.get(WorkflowExecution, execution_id)
        assert execution is not None
        assert execution.workflow_key == "create-podcast-list"
        assert execution.state == "running"
        assert execution.progress_message.chat_id == 2
        assert session.scalar(select(func.count()).select_from(TechnicalMessage)) == 1
        assert session.scalar(select(func.count()).select_from(WorkflowExecution)) == 1


@pytest.mark.parametrize(
    ("kwargs", "exception", "message"),
    [
        (
            {"workflow_key": "missing"},
            KeyError,
            "Unknown workflow: missing",
        ),
        (
            {"agent_key": "Missing Agent"},
            LookupError,
            "Agent 'Missing Agent' does not exist.",
        ),
        (
            {"chat_title": "Missing chat"},
            LookupError,
            "Chat 'Missing chat' not found.",
        ),
        (
            {"chat_title": "Other agent chat"},
            ValueError,
            "Chat does not belong to agent.",
        ),
    ],
)
def test_rejects_invalid_debug_context_without_partial_records(
    local_execution_manager, kwargs, exception, message
) -> None:
    manager, factory = local_execution_manager
    arguments = {
        "chat_title": "Debug chat",
        "workflow_key": "create-podcast-list",
    }
    if "agent_key" in kwargs:
        manager.client.agent_key = kwargs.pop("agent_key")
    arguments.update(kwargs)

    with pytest.raises(exception, match=message):
        manager.create_execution(**arguments)

    with factory() as session:
        assert session.scalar(select(func.count()).select_from(TechnicalMessage)) == 0
        assert session.scalar(select(func.count()).select_from(WorkflowExecution)) == 0


def test_rejects_configured_agent_missing_from_database(
    local_execution_manager,
) -> None:
    manager, factory = local_execution_manager
    with factory.begin() as session:
        session.query(Chat).delete()
        session.query(Agent).where(Agent.key == "podcast").delete()

    with pytest.raises(LookupError, match="Agent 'podcast' does not exist."):
        manager.create_execution("Debug chat", "create-podcast-list")

    with factory() as session:
        assert session.scalar(select(func.count()).select_from(TechnicalMessage)) == 0
        assert session.scalar(select(func.count()).select_from(WorkflowExecution)) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no"])


def test_run_workflow_uses_agent_api_and_key():
    agent = SimpleNamespace(key="news", persona="Persona", instructions="Instructions")
    client = SimpleNamespace(
        agent_key="news",
        http=SimpleNamespace(base_url="http://avalon.test"),
        api=SimpleNamespace(
            agents=SimpleNamespace(get_all=AsyncMock(return_value=[agent])),
            ui=SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(agentBearerToken="token"))),
        ),
        close=AsyncMock(),
    )
    manager = WorkflowExecutionManager(client)
    original_stdin = sys.stdin
    received = []

    async def workflow():
        received.append(json.load(sys.stdin))

    manager.run_workflow(workflow, 42, ["payload"])
    assert sys.stdin is original_stdin

    assert received[0]["avalon"]["agent_persona"] == "Persona"
    assert received[0]["avalon"]["agent_instructions"] == "Instructions"
    assert received[0]["avalon"]["agent_key"] == "news"
    assert "bearer_token" not in received[0]["avalon"]
    assert received[0]["avalon"]["workflow_execution_id"] == 42
    assert received[0]["payload"] == ["payload"]
    client.api.ui.get_token.assert_not_awaited()
    client.close.assert_awaited_once()


def test_manager_requires_agent_key():
    with pytest.raises(ValueError, match="requires a client with an agent_key"):
        WorkflowExecutionManager(SimpleNamespace(agent_key=None))
