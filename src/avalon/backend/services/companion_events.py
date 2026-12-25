"""In-process invalidation for changes to the active companion."""

from __future__ import annotations

import asyncio


class CompanionEventManager:
    """Notify subscribers when the process-local companion changes."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[None]] = set()

    def subscribe(self) -> asyncio.Queue[None]:
        queue: asyncio.Queue[None] = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[None]) -> None:
        self._subscribers.discard(queue)

    def publish(self) -> None:
        for queue in tuple(self._subscribers):
            queue.put_nowait(None)


_manager = CompanionEventManager()


def get_companion_event_manager() -> CompanionEventManager:
    return _manager
