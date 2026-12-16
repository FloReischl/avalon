"""Focused integration contracts for scheduled-task execution delegation."""

from types import SimpleNamespace

import pytest

from avalon.shared.service_models import WorkflowExecutionResponse

from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.services.scheduled_task_executor import ScheduledTaskExecutor


@pytest.mark.asyncio
async def test_prompt_task_uses_internal_chat_execution_without_user_turn(monkeypatch):
    calls = []

    class ChatService:
        async def execute_task(self, *args, **kwargs):
            calls.append((args, kwargs))

    task = SimpleNamespace(
        id=4, name="Report", task_type="prompt", prompt="Create report",
        use_context=False, agent_id=3,
    )
    executor = ScheduledTaskExecutor(ChatService(), None, None)  # type: ignore[arg-type]
    monkeypatch.setattr(executor, "_preflight_permissions", lambda agent_id: None)

    await executor(task, 8)

    assert calls == [
        ((8, "Create report"), {
            "use_context": False, "source_task_id": 4, "source_task_name": "Report", "think_mode": None,
        })
    ]


@pytest.mark.asyncio
async def test_workflow_task_passes_task_source_and_empty_context(monkeypatch):
    calls = []

    class WorkflowService:
        async def execute(self, *args, **kwargs):
            calls.append((args, kwargs))
            return WorkflowExecutionResponse(workflow_execution_id=12)

    class Executions:
        def __init__(self, factory):
            del factory

        def get(self, execution_id):
            assert execution_id == 12
            return SimpleNamespace(state="completed")

    class AuthorizationRepository:
        def __init__(self, factory):
            del factory

        def get_active_permission_sets(self, agent_id):
            assert agent_id == 3
            return [(SimpleNamespace(id=7), SimpleNamespace(context="workflow", key="execute"))]

        def get_active_grant(self, permission_set_id, now):
            assert permission_set_id == 7
            assert now is not None
            return SimpleNamespace()

    monkeypatch.setattr("avalon.backend.services.scheduled_task_executor.WorkflowExecutionRepository", Executions)
    monkeypatch.setattr(
        "avalon.backend.services.scheduled_task_executor.AuthorizationRepository",
        AuthorizationRepository,
    )
    task = SimpleNamespace(
        id=4, name="Report", task_type="workflow", workflow_key="report",
        workflow_payload='{"period":"daily"}', use_context=False, agent_id=3,
    )
    executor = ScheduledTaskExecutor(None, WorkflowService(), object())  # type: ignore[arg-type]

    async def authorize(task):
        assert task is task

    monkeypatch.setattr(executor, "_authorize_workflow", authorize)
    await executor(task, 8)

    assert calls[0][0][:3] == ("report", {"period": "daily"}, 8)
    assert calls[0][1] == {
        "use_context": False, "source_task_id": 4, "source_task_name": "Report",
        "non_interactive": True,
    }


@pytest.mark.asyncio
async def test_permission_preflight_blocks_prompt_before_chat_execution(monkeypatch):
    class AuthorizationRepository:
        def __init__(self, factory):
            del factory

        def get_active_permission_sets(self, agent_id):
            assert agent_id == 3
            return [
                (SimpleNamespace(id=7), SimpleNamespace(context="web", key="search")),
                (SimpleNamespace(id=8), SimpleNamespace(context="workflow", key="execute")),
            ]

        def get_active_grant(self, permission_set_id, now):
            assert permission_set_id in {7, 8}
            assert now is not None
            return SimpleNamespace() if permission_set_id == 7 else None

    class ChatService:
        async def execute_task(self, *args, **kwargs):
            raise AssertionError("must not execute")

    monkeypatch.setattr(
        "avalon.backend.services.scheduled_task_executor.AuthorizationRepository",
        AuthorizationRepository,
    )
    task = SimpleNamespace(
        id=4, name="Report", task_type="prompt", prompt="Create report",
        use_context=False, agent_id=3,
    )

    with pytest.raises(PermissionDenied, match="workflow/execute has no valid grant"):
        await ScheduledTaskExecutor(ChatService(), None, object())(task, 8)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_permission_preflight_allows_prompt_when_all_grants_are_active(monkeypatch):
    class AuthorizationRepository:
        def __init__(self, factory):
            del factory

        def get_active_permission_sets(self, agent_id):
            assert agent_id == 3
            return [
                (SimpleNamespace(id=7), SimpleNamespace(context="web", key="search")),
                (SimpleNamespace(id=8), SimpleNamespace(context="workflow", key="execute")),
            ]

        def get_active_grant(self, permission_set_id, now):
            assert permission_set_id in {7, 8}
            assert now is not None
            return SimpleNamespace()

    calls = []

    class ChatService:
        async def execute_task(self, *args, **kwargs):
            calls.append((args, kwargs))

    monkeypatch.setattr(
        "avalon.backend.services.scheduled_task_executor.AuthorizationRepository",
        AuthorizationRepository,
    )
    task = SimpleNamespace(
        id=4, name="Report", task_type="prompt", prompt="Create report",
        use_context=False, agent_id=3,
    )

    await ScheduledTaskExecutor(ChatService(), None, object())(task, 8)  # type: ignore[arg-type]

    assert calls
