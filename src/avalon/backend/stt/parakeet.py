"""CPU-only INT8 Parakeet speech-to-text service."""

import asyncio
import gc
from pathlib import Path
from typing import Any, Callable

from avalon.backend.stt.base import SttService

IDLE_UNLOAD_SECONDS = 600.0


class NvidiaParakeetSttService(SttService):
    """Lazy CPU/int8 Parakeet lifecycle with serialized inference."""
    def __init__(self, *, idle_unload_seconds: float = IDLE_UNLOAD_SECONDS, model_factory: Callable[..., Any] | None = None) -> None:
        self._idle_unload_seconds = idle_unload_seconds
        self._model_factory = model_factory
        self._model: Any | None = None
        self._lock = asyncio.Lock()
        self._audio_call_active = False
        self._idle_task: asyncio.Task[None] | None = None

    async def warm_up(self) -> None:
        work = asyncio.create_task(self._warm_up_locked())
        try:
            await asyncio.shield(work)
        except asyncio.CancelledError:
            work.add_done_callback(self._consume_background_result)
            raise

    async def _warm_up_locked(self) -> None:
        async with self._lock:
            self._cancel_idle()
            try:
                await asyncio.to_thread(self._warm_up_sync)
            finally:
                self._schedule_idle()

    async def transcribe(self, audio_path: Path) -> str:
        """Run one chunk, never concurrently with another Parakeet inference."""
        work = asyncio.create_task(
            self._transcribe_locked(audio_path),
            name="avalon-parakeet-inference",
        )
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError:
            # asyncio cannot stop the worker thread. Let it finish while it
            # continues to own the single-flight lock, but do not make the
            # cancelled audio turn wait for it.
            work.add_done_callback(self._consume_background_result)
            raise

    async def _transcribe_locked(self, audio_path: Path) -> str:
        async with self._lock:
            self._cancel_idle()
            try:
                return await asyncio.to_thread(
                    self._transcribe_sync,
                    audio_path,
                )
            finally:
                self._schedule_idle()

    @staticmethod
    def _consume_background_result(task: asyncio.Task[Any]) -> None:
        try:
            task.result()
        except BaseException:
            pass

    async def set_audio_call_active(self, active: bool) -> None:
        async with self._lock:
            self._audio_call_active = active
            if active:
                self._cancel_idle()
            else:
                self._schedule_idle()

    async def unload(self) -> None:
        async with self._lock:
            self._cancel_idle()
            await asyncio.to_thread(self._unload_sync)

    def _ensure_model(self) -> Any:
        if self._model is None:
            factory = self._model_factory
            if factory is None:
                from onnx_asr import load_model
                factory = load_model
            self._model = factory(
                "nemo-parakeet-tdt-0.6b-v3",
                quantization="int8",
                providers=["CPUExecutionProvider"],
            )
        return self._model

    def _warm_up_sync(self) -> None:
        import numpy as np

        self._ensure_model().recognize(np.zeros(16000, dtype=np.float32), sample_rate=16000)

    def _transcribe_sync(self, path: Path) -> str:
        return self._ensure_model().recognize(str(path), channel="mean").strip()

    def _unload_sync(self) -> None:
        self._model = None
        gc.collect()

    def _cancel_idle(self) -> None:
        task, self._idle_task = self._idle_task, None
        if task is not None:
            task.cancel()

    def _schedule_idle(self) -> None:
        if self._audio_call_active or self._model is None:
            return
        self._cancel_idle()
        self._idle_task = asyncio.create_task(self._unload_after_idle())

    async def _unload_after_idle(self) -> None:
        current = asyncio.current_task()
        try:
            await asyncio.sleep(self._idle_unload_seconds)
            async with self._lock:
                if not self._audio_call_active:
                    await asyncio.to_thread(self._unload_sync)
        except asyncio.CancelledError:
            return
        finally:
            if self._idle_task is current:
                self._idle_task = None
