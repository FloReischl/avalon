"""Scheduled-task management endpoints."""
import json
from fastapi import APIRouter, Depends, HTTPException, Request, status
from avalon.shared.api_schemas import ScheduledTaskRequest, ScheduledTaskResponse
from avalon.backend.api.routes.chats import get_chat_repository
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory

router = APIRouter(prefix="/tasks", tags=["tasks"])

def get_repository():
    engine = create_database_engine()
    try:
        yield ScheduledTaskRepository(create_session_factory(engine))
    finally:
        engine.dispose()

def _response(task, scheduler) -> ScheduledTaskResponse:
    data = {name: getattr(task, name) for name in ScheduledTaskRequest.model_fields}
    if data["weekdays"] is not None:
        data["weekdays"] = json.loads(data["weekdays"])
    data.update(id=task.id, last_execution_at=task.last_execution_at,
        last_execution_status=task.last_execution_status, next_execution_at=task.next_execution_at,
        runtime_status=(scheduler.runtime_status(task.id) or "").lower() or None)
    return ScheduledTaskResponse(**data)

def _task_or_404(task_id, repository):
    task = repository.get_task(task_id)
    if task is None: raise HTTPException(404, f"Task {task_id} does not exist.")
    return task

@router.get("", response_model=list[ScheduledTaskResponse])
def list_tasks(request: Request, repository=Depends(get_repository)):
    scheduler = request.app.state.scheduled_task_scheduler
    return [_response(task, scheduler) for task in repository.list_tasks()]

@router.get("/{task_id}", response_model=ScheduledTaskResponse)
def get_task(task_id: int, request: Request, repository=Depends(get_repository)):
    return _response(_task_or_404(task_id, repository), request.app.state.scheduled_task_scheduler)

@router.post("", response_model=ScheduledTaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(body: ScheduledTaskRequest, request: Request, repository=Depends(get_repository)):
    try: task = repository.create_task(**body.model_dump())
    except ValueError as error: raise HTTPException(422, str(error)) from error
    return _response(task, request.app.state.scheduled_task_scheduler)

@router.put("/{task_id}", response_model=ScheduledTaskResponse)
def update_task(task_id: int, body: ScheduledTaskRequest, request: Request, repository=Depends(get_repository)):
    if _task_or_404(task_id, repository).task_type == "system":
        raise HTTPException(403, "System tasks cannot be modified.")
    try: task = repository.update_task(task_id, **body.model_dump())
    except ValueError as error: raise HTTPException(422, str(error)) from error
    if task is None: raise HTTPException(404, f"Task {task_id} does not exist.")
    return _response(task, request.app.state.scheduled_task_scheduler)

@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: int, request: Request, repository=Depends(get_repository)):
    if _task_or_404(task_id, repository).task_type == "system":
        raise HTTPException(403, "System tasks cannot be deleted.")
    scheduler = request.app.state.scheduled_task_scheduler
    deleted = await scheduler.delete_task(task_id)
    if deleted is None:
        raise HTTPException(409, "Task is running.")
    if not deleted:
        raise HTTPException(404, f"Task {task_id} does not exist.")

@router.post("/{task_id}/execute", status_code=status.HTTP_202_ACCEPTED)
async def execute_task(task_id: int, request: Request, repository=Depends(get_repository)):
    _task_or_404(task_id, repository)
    if not await request.app.state.scheduled_task_scheduler.enqueue_task(task_id):
        raise HTTPException(409, "Task is already queued or running.")
