import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from avalon.backend.services.workflows import WorkflowExecutionError, WorkflowService
from avalon.backend.services.inference_queue import InferenceTurn, current_inference_turn
from avalon.backend.workflows_config import WorkflowsConfig
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.workflow_execution_repository import WorkflowExecutionRepository
import avalon.backend.user_config as user_config_mod


WORKFLOW_FILE = Path(__file__).resolve().parents[2] / "src" / "avalon" / "workflows" / "test-workflow.py"
OUTPUT_FILE = Path("/tmp/avalon/test-output.txt")


def workflow_config(path: Path = WORKFLOW_FILE) -> WorkflowsConfig:
    return WorkflowsConfig.model_validate(
        {"workflows": [{"key": "test-workflow", "file_path": str(path)}]}
    )


@pytest.fixture(autouse=True)
def configured_avatar_state(monkeypatch: pytest.MonkeyPatch) -> None:
    agent = SimpleNamespace(
        key="default", persona="Test Persona", instructions="Test Instructions"
    )
    monkeypatch.setattr(
        "avalon.backend.services.workflows.get_avalon_state",
        lambda: SimpleNamespace(
            current_avatar=agent,
            get_agent=lambda key: agent if key == "default" else None,
        ),
    )
    monkeypatch.setattr(
        user_config_mod,
        "_user_config",
        SimpleNamespace(chat=SimpleNamespace(agent_key="default")),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("queue_id", [None, "queue-turn"])
async def test_executes_registered_workflow_with_json_stdin(tmp_path: Path, queue_id: str | None) -> None:
    OUTPUT_FILE.unlink(missing_ok=True)
    payload = {"message": "Hallo Kenny", "items": [1, True, None]}
    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chat_repository = ChatRepository(factory)
    chat = chat_repository.create_chat_with_message(
        "Workflow", "user", "Starte den Workflow"
    )
    service = WorkflowService(
        workflow_config(),
        WorkflowExecutionRepository(factory),
        chat_repository,
    )

    token = current_inference_turn.set(InferenceTurn(queue_id) if queue_id else None)
    try:
        execution_response = await service.execute(
            "test-workflow", payload, chat.id, "turn-1", "http://localhost", chat.agent_id
        )
    finally:
        current_inference_turn.reset(token)
    await asyncio.wait_for(service.wait_for_completion(execution_response.workflow_execution_id), timeout=5)

    try:
        output = OUTPUT_FILE.read_text(encoding="utf-8")
        envelope = json.loads(output.split("\n", 1)[1])
        assert envelope["payload"] == payload
        assert envelope["avalon"]["workflow_execution_id"] == execution_response.workflow_execution_id
        assert envelope["avalon"]["invocation_id"] == (queue_id or "turn-1")
        assert envelope["avalon"]["backend_url"] == "http://localhost"
        assert envelope["avalon"]["agent_key"] == "default"
        assert "bearer_token" not in envelope["avalon"]
        assert "agent_persona" not in envelope["avalon"]
        assert "agent_instructions" not in envelope["avalon"]
        assert envelope["avalon"]["model_context"] == [
            {"role": "user", "content": "Starte den Workflow"}
        ]
        assert envelope["avalon"]["current_datetime"].endswith(
            "(Europe/Berlin)\nAktueller Ort: München, Deutschland"
        )
        execution = WorkflowExecutionRepository(factory).get(execution_response.workflow_execution_id)
        assert execution.state == "completed"
        assert execution.progress_message.agent_id == chat.agent_id
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_unknown_workflow_does_not_start_a_process(monkeypatch) -> None:
    started = False

    async def create_process(*args, **kwargs):
        nonlocal started
        del args, kwargs
        started = True
        raise AssertionError("must not start")

    monkeypatch.setattr("avalon.backend.services.workflows.asyncio.create_subprocess_exec", create_process)

    with pytest.raises(WorkflowExecutionError, match="Unknown workflow"):
        await WorkflowService(workflow_config()).execute(
            "unknown", {"value": 1}, 1, "turn-1", "http://localhost", 1
        )

    assert not started


@pytest.mark.asyncio
async def test_missing_parent_agent_fails_before_workflow_resolution_or_start(
    monkeypatch,
) -> None:
    started = False

    async def create_process(*args, **kwargs):
        nonlocal started
        del args, kwargs
        started = True
        raise AssertionError("must not start")

    monkeypatch.setattr("avalon.backend.services.workflows.asyncio.create_subprocess_exec", create_process)

    with pytest.raises(WorkflowExecutionError, match="parent agent"):
        await WorkflowService(workflow_config()).execute(
            "test-workflow", {}, 1, "turn-1", "http://localhost", None  # type: ignore[arg-type]
        )

    assert not started


@pytest.mark.asyncio
async def test_nonzero_workflow_exit_marks_execution_failed(tmp_path: Path) -> None:
    failing = tmp_path / "failing.py"
    failing.write_text("import sys\nsys.exit(3)\n", encoding="utf-8")

    database = tmp_path / "avalon.sqlite"
    run_migrations(database)
    engine = create_database_engine(database)
    factory = create_session_factory(engine)
    chat = ChatRepository(factory).create_chat("Workflow")
    repository = WorkflowExecutionRepository(factory)
    try:
        service = WorkflowService(
            workflow_config(failing),
            repository,
            ChatRepository(factory),
        )
        execution_response = await service.execute(
            "test-workflow", ["payload"], chat.id, "turn-1", "http://localhost", chat.agent_id
        )
        with pytest.raises(WorkflowExecutionError, match="Workflow execution failed"):
            await asyncio.wait_for(service.wait_for_completion(execution_response.workflow_execution_id), timeout=5)
        execution = repository.get(execution_response.workflow_execution_id)
        assert execution is not None
        assert execution.state == "failed"
        assert execution.progress_message.messages == '["Workflow failed (exit code 3)"]'
    finally:
        engine.dispose()
