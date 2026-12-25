"""Process-local state for Avalon's single companion audio call."""

import asyncio
import threading
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _Subscriber:
    queue: asyncio.Queue[None]
    loop: asyncio.AbstractEventLoop


class AudioCallAlreadyActiveError(RuntimeError):
    """Raised when a second call is started while one is already active."""


@dataclass(frozen=True)
class AudioCallStatus:
    """The frontend-visible state of the one active audio call."""

    active: bool
    chat_id: int | None
    turn_active: bool
    pending_speech: str | None = None


class AudioCallState:
    """Own the state of Avalon's one process-local companion call.

    The companion remains responsible for driving the call.  This object is only
    the backend source of truth that other frontend windows can query.
    """

    def __init__(self) -> None:
        self._active = False
        self._chat_id: int | None = None
        self.think_mode: bool | str | None = None
        self.agent_key = "default"
        self.model_key: str | None = None
        self._turn_active = False
        self._pending_speech: str | None = None
        self._subscribers: set[_Subscriber] = set()
        self._subscribers_lock = threading.Lock()

    def subscribe(self) -> asyncio.Queue[None]:
        queue: asyncio.Queue[None] = asyncio.Queue()
        subscriber = _Subscriber(queue, asyncio.get_running_loop())
        with self._subscribers_lock:
            self._subscribers.add(subscriber)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[None]) -> None:
        with self._subscribers_lock:
            self._subscribers = {
                subscriber for subscriber in self._subscribers
                if subscriber.queue is not queue
            }

    def _publish_if_changed(self, previous: AudioCallStatus) -> None:
        if self.get_status() == previous:
            return
        with self._subscribers_lock:
            for subscriber in self._subscribers:
                subscriber.loop.call_soon_threadsafe(subscriber.queue.put_nowait, None)

    def get_status(self) -> AudioCallStatus:
        return AudioCallStatus(
            active=self._active,
            chat_id=self._chat_id,
            turn_active=self._turn_active,
            pending_speech=self._pending_speech,
        )

    def start(self, chat_id: int | None = None, think_mode: bool | str | None = None, agent_key: str = "default", model_key: str | None = None) -> AudioCallStatus:
        if self._active:
            raise AudioCallAlreadyActiveError("An audio call is already active.")

        previous = self.get_status()
        self._active = True
        self._chat_id = chat_id
        self.think_mode = think_mode
        self.agent_key = agent_key
        self.model_key = model_key
        self._turn_active = False
        self._publish_if_changed(previous)
        return self.get_status()

    def bind_chat(self, chat_id: int) -> AudioCallStatus:
        if not self._active:
            raise RuntimeError("Cannot bind a chat without an active audio call.")

        if self._chat_id is not None and self._chat_id != chat_id:
            raise RuntimeError("The active audio call is already bound to another chat.")

        previous = self.get_status()
        self._chat_id = chat_id
        self._publish_if_changed(previous)
        return self.get_status()

    def set_turn_active(self, active: bool) -> AudioCallStatus:
        if not self._active:
            raise RuntimeError("Cannot update a turn without an active audio call.")

        previous = self.get_status()
        self._turn_active = active
        self._publish_if_changed(previous)
        return self.get_status()

    def end(self) -> AudioCallStatus:
        previous = self.get_status()
        self._active = False
        self._chat_id = None
        self.think_mode = None
        self.agent_key = "default"
        self.model_key = None
        self._turn_active = False
        self._pending_speech = None
        self._publish_if_changed(previous)
        return self.get_status()

    def queue_speech(self, text: str) -> None:
        if self._active and text:
            previous = self.get_status()
            self._pending_speech = text
            self._publish_if_changed(previous)

    def consume_speech(self) -> str | None:
        previous = self.get_status()
        text = self._pending_speech
        self._pending_speech = None
        self._publish_if_changed(previous)
        return text
