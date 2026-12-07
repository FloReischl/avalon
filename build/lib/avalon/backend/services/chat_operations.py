"""Process-local exclusion for operations on one persistent chat."""

from collections.abc import Callable
from threading import Lock, RLock
from typing import TypeVar


T = TypeVar("T")


class ChatOperation:
    """One acquired chat-operation lock, released at most once."""

    def __init__(self, lock: Lock) -> None:
        self._lock = lock
        self._released = False

    def release(self) -> None:
        if not self._released:
            self._lock.release()
            self._released = True


class ChatOperationRegistry:
    """Keep a chat turn and chat-agent assignment mutually exclusive."""

    def __init__(self) -> None:
        self._guard = RLock()
        self._locks: dict[int, Lock] = {}

    def try_acquire(self, chat_id: int) -> bool:
        with self._guard:
            lock = self._locks.setdefault(chat_id, Lock())
            return lock.acquire(blocking=False)

    def try_acquire_operation(self, chat_id: int) -> ChatOperation | None:
        """Acquire a lock whose release remains tied to this operation."""
        with self._guard:
            lock = self._locks.setdefault(chat_id, Lock())
            if not lock.acquire(blocking=False):
                return None
            return ChatOperation(lock)

    def create_and_acquire(self, create: Callable[[], T], chat_id: Callable[[T], int]) -> T:
        """Create a chat and reserve its operation before assignment can run."""
        with self._guard:
            result = create()
            created_chat_id = chat_id(result)
            lock = self._locks.setdefault(created_chat_id, Lock())
            acquired = lock.acquire(blocking=False)
            if not acquired:
                raise RuntimeError(
                    f"Chat {created_chat_id} already has an active operation."
                )
            return result

    def create_and_acquire_operation(
        self,
        create: Callable[[], T],
        chat_id: Callable[[T], int],
    ) -> tuple[T, ChatOperation]:
        """Create a chat and return its operation-specific lock."""
        with self._guard:
            result = create()
            created_chat_id = chat_id(result)
            lock = self._locks.setdefault(created_chat_id, Lock())
            acquired = lock.acquire(blocking=False)
            if not acquired:
                raise RuntimeError(
                    f"Chat {created_chat_id} already has an active operation."
                )
            return result, ChatOperation(lock)

    def release(self, chat_id: int) -> None:
        with self._guard:
            lock = self._locks.get(chat_id)
        if lock is None:
            raise RuntimeError(f"Chat {chat_id} has no active operation.")
        lock.release()


chat_operations = ChatOperationRegistry()
