"""Serialize complete inference turns and their deferred operations."""

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from uuid import uuid4
from avalon.backend.runtime.base import ModelRuntime

logger = logging.getLogger(__name__)


@dataclass
class InferenceTurn:
    invocation_id: str
    deferred: deque[Callable[[], Awaitable[None]]] = field(default_factory=deque)
    runtime: ModelRuntime | None = None
    think_mode: bool | None = None

    def defer(self, operation: Callable[[], Awaitable[None]]) -> None:
        self.deferred.append(operation)

    async def finish(self) -> None:
        if self.deferred:
            logger.info("Starting deferred operations for invocation %s", self.invocation_id)
        while self.deferred:
            await self.deferred.popleft()()


current_inference_turn: ContextVar[InferenceTurn | None] = ContextVar(
    "avalon_inference_turn", default=None
)


class InferenceQueue:
    """A FIFO lock for whole turns, with explicit cross-request nesting."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._active: InferenceTurn | None = None

    async def acquire(self, invocation_id: str | None = None) -> tuple[InferenceTurn, bool]:
        active = self._active
        if invocation_id is not None and active is not None and invocation_id == active.invocation_id:
            logger.debug("Joining inference invocation %s", invocation_id)
            return active, False
        logger.debug(
            "Waiting for inference queue: requested invocation=%s active invocation=%s",
            invocation_id, active.invocation_id if active is not None else None,
        )
        await self._lock.acquire()
        turn = InferenceTurn(str(uuid4()))
        self._active = turn
        logger.info("Starting inference invocation %s", turn.invocation_id)
        return turn, True

    def release(self, turn: InferenceTurn, owner: bool) -> None:
        if owner:
            if self._active is not turn:
                raise RuntimeError("Invalid inference queue owner")
            self._active = None
            self._lock.release()
            logger.info("Finished inference invocation %s", turn.invocation_id)


inference_queue = InferenceQueue()
