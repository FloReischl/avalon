"""In-process invalidation for persisted chats and messages."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _Subscriber:
    queue: asyncio.Queue[None]
    loop: asyncio.AbstractEventLoop


class ChatEventManager:
    """Notify subscribers after a chat persistence operation commits."""

    def __init__(self) -> None:
        self._subscribers: set[_Subscriber] = set()
        self._lock = threading.Lock()

    def subscribe(self) -> asyncio.Queue[None]:
        queue: asyncio.Queue[None] = asyncio.Queue()
        subscriber = _Subscriber(queue, asyncio.get_running_loop())
        with self._lock:
            self._subscribers.add(subscriber)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[None]) -> None:
        with self._lock:
            self._subscribers = {
                subscriber
                for subscriber in self._subscribers
                if subscriber.queue is not queue
            }

    def publish(self) -> None:
        with self._lock:
            for subscriber in self._subscribers:
                subscriber.loop.call_soon_threadsafe(subscriber.queue.put_nowait, None)


_manager = ChatEventManager()


def get_chat_event_manager() -> ChatEventManager:
    return _manager
