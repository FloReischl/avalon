"""Application service for local text-to-speech lifecycle."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import uuid4

import anyio

from avalon.backend.tts.base import TextToSpeech


class TtsBusyError(RuntimeError):
    """Raised when synthesis is already in progress."""


@dataclass(frozen=True, slots=True)
class TtsResult:
    """Synthesized WAV audio and its frontend playback identity."""

    playback_id: str
    audio: bytes


@dataclass(frozen=True, slots=True)
class TtsStreamResult:
    playback_id: str
    audio: AsyncIterator[bytes]


class TtsService:
    """Own one local TTS engine and its synthesis/playback lifecycle."""

    def __init__(
        self,
        engine: TextToSpeech,
        *,
        idle_unload_seconds: float = 300.0,
    ) -> None:
        self._engine = engine
        self._idle_unload_seconds = idle_unload_seconds
        self._state_lock = asyncio.Lock()
        self._synthesis_active = False
        self._stream_finished: asyncio.Event | None = None
        self._active_playback_id: str | None = None
        self._idle_unload_task: asyncio.Task[None] | None = None

    async def synthesize(self, text: str, voice: str) -> TtsResult:
        """Synthesize one response without queueing concurrent requests."""
        async with self._state_lock:
            if self._synthesis_active:
                raise TtsBusyError("TTS synthesis is already active.")

            self._synthesis_active = True
            self._active_playback_id = None
            self._cancel_idle_unload()

        synthesis_task = asyncio.create_task(
            self._engine.synthesize(text, voice)
        )

        try:
            audio = await asyncio.shield(synthesis_task)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(synthesis_task)
            except Exception:
                pass

            async with self._state_lock:
                self._synthesis_active = False
                self._schedule_idle_unload()
            raise
        except Exception:
            async with self._state_lock:
                self._synthesis_active = False
                self._schedule_idle_unload()
            raise

        async with self._state_lock:
            self._synthesis_active = False
            playback_id = uuid4().hex
            self._active_playback_id = playback_id


        return TtsResult(
            playback_id=playback_id,
            audio=audio,
        )

    async def synthesize_streaming(self, text: str, voice: str) -> TtsStreamResult:
        """Reserve the engine for a streaming synthesis."""
        if not text.strip():
            raise ValueError("TTS text must not be empty.")
        async with self._state_lock:
            if self._synthesis_active:
                raise TtsBusyError("TTS synthesis is already active.")
            self._synthesis_active = True
            playback_id = uuid4().hex
            finished = asyncio.Event()
            self._stream_finished = finished
            self._active_playback_id = playback_id
            self._cancel_idle_unload()

        async def stream() -> AsyncIterator[bytes]:
            completed = False
            failed = False
            engine_stream = None
            try:
                engine_stream = self._engine.synthesize_streaming(text, voice)
                async for audio in engine_stream:
                    yield audio
                completed = True
            except Exception:
                failed = True
                raise
            finally:
                with anyio.CancelScope(shield=True):
                    try:
                        if engine_stream is not None:
                            await engine_stream.aclose()
                    finally:
                        async with self._state_lock:
                            self._synthesis_active = False
                            self._stream_finished = None
                            finished.set()
                            if not completed and not failed and self._active_playback_id == playback_id:
                                self._active_playback_id = None
                            if self._active_playback_id is None:
                                self._schedule_idle_unload()

        return TtsStreamResult(playback_id=playback_id, audio=stream())

    async def playback_ended(self, playback_id: str) -> None:
        """Start the idle countdown only for the currently active playback."""
        finished = None
        async with self._state_lock:
            if playback_id != self._active_playback_id:
                return

            self._active_playback_id = None
            if not self._synthesis_active:
                self._schedule_idle_unload()
            else:
                finished = self._stream_finished
        if finished is not None:
            await finished.wait()

    def _cancel_idle_unload(self) -> None:
        task = self._idle_unload_task
        self._idle_unload_task = None

        if task is not None:
            task.cancel()

    def _schedule_idle_unload(self) -> None:
        self._cancel_idle_unload()
        self._idle_unload_task = asyncio.create_task(
            self._unload_after_idle()
        )

    async def unload(self) -> None:
        """Stop the engine during regular backend shutdown."""
        self._cancel_idle_unload()
        await self._engine.unload()

    async def _unload_after_idle(self) -> None:
        current_task = asyncio.current_task()

        try:
            await asyncio.sleep(self._idle_unload_seconds)

            async with self._state_lock:
                if (
                    self._synthesis_active
                    or self._active_playback_id is not None
                ):
                    return

                await self._engine.unload()
        except asyncio.CancelledError:
            return
        finally:
            if self._idle_unload_task is current_task:
                self._idle_unload_task = None
