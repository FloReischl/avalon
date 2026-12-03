from app.api.schemas import ScheduledTaskRequest, ScheduledTaskResponse

from ._base import ApiClientBase


class TasksClient(ApiClientBase):
    async def get_all(self, *, timeout: float | None = None) -> list[ScheduledTaskResponse]:
        return await self._models(ScheduledTaskResponse, method="get", path="tasks", timeout=timeout)

    async def create(
        self, request: ScheduledTaskRequest, *, timeout: float | None = None
    ) -> ScheduledTaskResponse:
        return await self._model(
            ScheduledTaskResponse, method="post", path="tasks", body=request, timeout=timeout
        )

    async def delete(self, *, task_id: int, timeout: float | None = None) -> None:
        await self._empty(method="delete", path=f"tasks/{task_id}", timeout=timeout)

    async def get(self, *, task_id: int, timeout: float | None = None) -> ScheduledTaskResponse:
        return await self._model(
            ScheduledTaskResponse, method="get", path=f"tasks/{task_id}", timeout=timeout
        )

    async def update(
        self, *, task_id: int, request: ScheduledTaskRequest, timeout: float | None = None
    ) -> ScheduledTaskResponse:
        return await self._model(
            ScheduledTaskResponse, method="put", path=f"tasks/{task_id}",
            body=request, timeout=timeout,
        )

    async def execute(self, *, task_id: int, timeout: float | None = None) -> None:
        await self._empty(method="post", path=f"tasks/{task_id}/execute", timeout=timeout)
