"""Sequential faster-whisper to text-LLM audio orchestration."""

import asyncio
import logging
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from avalon.backend.audio.capture import CapturedAudio, PipeWireRecorder
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.runtime.base import ModelRuntime
from avalon.backend.services.context_compression import (
    ContextCompressionService,
    build_active_context,
    parse_compressed_context,
)
from avalon.backend.stt.whisper import (
    AudioChunk,
    FasterWhisperSttService,
    merge_transcripts,
)
from avalon.backend.agents_config import AgentConfig
from avalon.backend.services.audio_call import AudioCallState
from avalon.backend.models_config import get_models_config
from avalon.backend.services.think_mode_decision import ThinkModeDecision, previous_text_turn

logger = logging.getLogger(__name__)

STT_COMPLETION_TIMEOUT_SECONDS = 30.0


class AudioTurnError(RuntimeError):
    """A client-visible audio turn failure."""


@dataclass(frozen=True, slots=True)
class AudioStreamEvent:
    kind: Literal["chat", "assistant", "transcript", "assistant_done", "processing"]
    text: str = ""


@dataclass(slots=True)
class _StreamingTranscription:
    """One capture-local, serial Whisper work queue."""

    stt: FasterWhisperSttService
    queue: asyncio.Queue[AudioChunk | None]
    transcript: str = ""
    task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self.task = asyncio.create_task(
            self._consume(),
            name="avalon-streaming-whisper",
        )

    async def enqueue(self, chunk: AudioChunk) -> None:
        logger.debug("[audio-timing] STT chunk available start=%.3fs end=%.3fs", chunk.start_seconds, chunk.end_seconds)
        self.queue.put_nowait(chunk)

    async def finish(self) -> str:
        self.queue.put_nowait(None)
        if self.task is None:
            raise RuntimeError("Streaming transcription was not started.")
        try:
            await asyncio.wait_for(
                asyncio.shield(self.task),
                timeout=STT_COMPLETION_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            logger.exception("[audio-chat] transcription timeout")
            raise AudioTurnError("Sprachverarbeitung abgelaufen") from exc
        return self.transcript.strip()

    async def cancel(self) -> None:
        if self.task is None:
            return
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)

    async def _consume(self) -> None:
        while True:
            chunk = await self.queue.get()
            if chunk is None:
                return
            try:
                logger.debug("[audio-timing] STT chunk processing started start=%.3fs end=%.3fs", chunk.start_seconds, chunk.end_seconds)
                self.transcript = merge_transcripts(
                    self.transcript,
                    await self.stt.transcribe(chunk.path),
                )
                logger.debug("[audio-timing] STT chunk processing finished start=%.3fs end=%.3fs", chunk.start_seconds, chunk.end_seconds)
            except Exception as exc:
                logger.exception("[audio-chat] transcription failed")
                raise AudioTurnError(
                    "Sprachverarbeitung fehlgeschlagen",
                ) from exc


class AudioTextChatService:
    """Turn captured speech into a final text turn before LLM generation."""

    def __init__(
        self,
        recorder: PipeWireRecorder,
        runtime: ModelRuntime,
        repository: ChatRepository | None = None,
        agents_provider: Callable[[], tuple[AgentConfig, ...]] | None = None,
        compression_service: ContextCompressionService | None = None,
        stt: FasterWhisperSttService | None = None,
        model_key_provider: Callable[[], str] | None = None,
        call_state_provider: Callable[[], AudioCallState] | None = None,
    ) -> None:
        self._model_key_provider = model_key_provider
        self._call_state_provider = call_state_provider
        self._recorder = recorder
        self._runtime = runtime
        self._repository = repository
        self._agents_provider = agents_provider
        self._compression_service = compression_service
        self._stt = stt or FasterWhisperSttService()
        self._compression_tasks: set[asyncio.Task[object]] = set()
        self._recording_transcription: _StreamingTranscription | None = None
        self._recording_warmup_task: asyncio.Task[None] | None = None

    async def start_recording(self) -> None:
        if self._recording_transcription is not None:
            raise AudioTurnError("Eine Sprachaufnahme läuft bereits.")

        transcription = _StreamingTranscription(
            stt=self._stt,
            queue=asyncio.Queue(),
        )
        transcription.start()
        self._recording_transcription = transcription
        try:
            # Capture must become active immediately. Whisper loading starts
            # independently afterwards and must not delay microphone startup.
            await self._recorder.start(transcription.enqueue)
            warmup_task = asyncio.create_task(
                self._warm_up_ptt(transcription),
                name="avalon-ptt-whisper-warmup",
            )
            warmup_task.add_done_callback(self._consume_background_task_result)
            self._recording_warmup_task = warmup_task
        except BaseException:
            self._recording_transcription = None
            await transcription.cancel()
            raise

    async def _warm_up_ptt(
        self,
        transcription: _StreamingTranscription,
    ) -> None:
        try:
            await self._stt.warm_up()
        except BaseException as exc:
            if self._recording_transcription is transcription:
                await self._recorder.abort()
            raise AudioTurnError(
                "Sprachverarbeitung konnte nicht gestartet werden",
            ) from exc

    @staticmethod
    def _consume_background_task_result(task: asyncio.Task[None]) -> None:
        try:
            task.result()
        except BaseException:
            pass

    async def abort_recording(self) -> None:
        transcription, self._recording_transcription = (
            self._recording_transcription,
            None,
        )
        self._recording_warmup_task = None
        try:
            await self._recorder.abort()
        finally:
            if transcription is not None:
                await transcription.cancel()

    async def warm_up_stt(self) -> None:
        """Load Whisper before an audio call becomes active."""
        await self._stt.warm_up()

    async def set_audio_call_active(self, active: bool) -> None:
        """Keep Whisper resident for the duration of an active audio call."""
        await self._stt.set_audio_call_active(active)

    def terminal_compression_error(
        self,
        chat_id: int | None,
    ) -> str | None:
        if chat_id is None or self._repository is None:
            return None
        chat = self._repository.get_chat(chat_id)
        return None if chat is None else chat.compression_error_code

    async def stream_response_with_transcription(
        self,
        messages: list[dict[str, str]],
        chat_id: int | None = None,
        *, think_mode: bool | str | None = None, agent_key: str | None = None,
        runtime_factory: Callable[[], Awaitable[ModelRuntime]] | None = None, model_key: str | None = None,
    ) -> AsyncIterator[AudioStreamEvent]:
        transcription, self._recording_transcription = (
            self._recording_transcription,
            None,
        )
        warmup_task, self._recording_warmup_task = (
            self._recording_warmup_task,
            None,
        )
        if transcription is None:
            raise AudioTurnError("Keine aktive Sprachaufnahme.")

        captured: CapturedAudio | None = None
        try:
            # A warm-up failure may already have aborted capture. Surface that
            # failure before asking the recorder to stop a no-longer-active
            # recording.
            if warmup_task is not None and warmup_task.done():
                await warmup_task

            captured = await self._recorder.stop()

            # Recording stops immediately when requested; only afterwards may
            # we wait for a still-running model load.
            if warmup_task is not None:
                await warmup_task

            transcript = await transcription.finish()
        except BaseException:
            if captured is not None:
                await self._cleanup_capture(captured)
            await transcription.cancel()
            raise

        async for event in self._stream_turn(
            captured,
            messages,
            chat_id,
            transcript=transcript,
            think_mode=think_mode,
            agent_key=agent_key,
            runtime_factory=runtime_factory,
            model_key=model_key,
        ):
            yield event

    async def stream_dialog_response_with_transcription(
        self,
        messages: list[dict[str, str]],
        chat_id: int | None = None,
        *, think_mode: bool | str | None = None, runtime_factory: Callable[[], Awaitable[ModelRuntime]] | None = None,
        model_key: str | None = None,
    ) -> AsyncIterator[AudioStreamEvent]:
        transcription = _StreamingTranscription(
            stt=self._stt,
            queue=asyncio.Queue(),
        )
        transcription.start()

        captured: CapturedAudio | None = None
        try:
            logger.debug("[audio-timing] dialog listening started chat_id=%s", chat_id)
            captured = await self._recorder.capture_dialog_turn(
                transcription.enqueue,
            )
            logger.debug("[audio-timing] dialog capture finished chat_id=%s duration=%.3fs", chat_id, captured.duration_seconds)
            yield AudioStreamEvent(kind="processing")
            logger.debug("[audio-timing] waiting for remaining STT work chat_id=%s", chat_id)
            transcript = await transcription.finish()
            logger.info("[audio-timing] STT text ready chat_id=%s characters=%d", chat_id, len(transcript))
        except BaseException:
            if captured is not None:
                await self._cleanup_capture(captured)
            await transcription.cancel()
            raise

        async for event in self._stream_turn(
            captured,
            messages,
            chat_id,
            transcript=transcript,
            think_mode=think_mode,
            runtime_factory=runtime_factory,
            model_key=model_key,
        ):
            yield event

    async def _stream_turn(
        self,
        captured: CapturedAudio,
        messages: list[dict[str, str]],
        chat_id: int | None,
        *,
        transcript: str,
        think_mode: bool | str | None = None,
        agent_key: str | None = None,
        runtime_factory: Callable[[], Awaitable[ModelRuntime]] | None = None,
        model_key: str | None = None,
    ) -> AsyncIterator[AudioStreamEvent]:
        try:
            if not transcript.strip():
                raise AudioTurnError("Keine Sprache erkannt")

            call = self._call_state_provider() if self._call_state_provider else None
            call_status = call.get_status() if call is not None else None
            is_call_turn = call_status is not None and call_status.active and call_status.chat_id == chat_id
            context, persistent_chat_id = self._persist_and_build_context(
                transcript,
                messages,
                chat_id,
                None if think_mode == "auto" else think_mode,
                agent_key,
                model_key,
            )
            yield AudioStreamEvent(kind="transcript", text=transcript)
            if persistent_chat_id is not None:
                yield AudioStreamEvent(kind="chat", text=str(persistent_chat_id))

            resolved_think_mode = think_mode
            if think_mode == "auto":
                if is_call_turn:
                    resolved_think_mode = False
                    logger.info("Think mode decision: false (audio call)")
                else:
                    history = (self._repository.get_text_messages(persistent_chat_id)
                               if self._repository is not None and persistent_chat_id is not None
                               else [*messages, {"role": "user", "content": transcript}])
                    resolved_think_mode = await ThinkModeDecision(get_models_config()).decide(
                        transcript, previous_text_turn(history)
                    )
                from avalon.backend.services.inference_queue import current_inference_turn
                inference_turn = current_inference_turn.get()
                if inference_turn is not None:
                    inference_turn.think_mode = resolved_think_mode

            model_key = model_key if model_key is not None else (self._model_key_provider() if self._model_key_provider else None)
            logger.info(
                "[audio-timing] input-text length: %d | llm: %s | think: %s",
                len(transcript), model_key, "null" if think_mode is None else str(think_mode).lower(),
            )
            assistant_chunks: list[str] = []
            first_chunk_logged = False
            logger.debug("[audio-timing] LLM generation started chat_id=%s", persistent_chat_id)
            runtime = await runtime_factory() if runtime_factory is not None else self._runtime
            async for chunk in runtime.generate_text_stream(
                context, **({"think": resolved_think_mode} if resolved_think_mode is not None else {})
            ):
                if not first_chunk_logged and chunk:
                    logger.info("[audio-timing] first LLM chunk received chat_id=%s", persistent_chat_id)
                    first_chunk_logged = True
                assistant_chunks.append(chunk)
                yield AudioStreamEvent(kind="assistant", text=chunk)

            if not assistant_chunks:
                raise AudioTurnError("Sprachantwort konnte nicht erzeugt werden")

            logger.debug("[audio-timing] LLM generation finished chat_id=%s chunks=%d", persistent_chat_id, len(assistant_chunks))

            if persistent_chat_id is not None:
                self._repository.add_message(
                    persistent_chat_id,
                    "assistant",
                    "".join(assistant_chunks),
                    **({"model_key": model_key, "think_mode": None if think_mode == "auto" else think_mode,
                        **({"preserve_think_mode": True} if think_mode == "auto" else {})} if model_key is not None else {}),
                )
                self._schedule_compression(persistent_chat_id)
            yield AudioStreamEvent(kind="assistant_done")
            if persistent_chat_id is not None:
                call = self._call_state_provider() if self._call_state_provider else None
                if call is None or not call.get_status().active:
                    from avalon.backend.services.chat import ChatService
                    from avalon.backend.services.inference_queue import current_inference_turn

                    async def title() -> None:
                        await ChatService(runtime, self._repository)._try_auto_title(persistent_chat_id)

                    inference_turn = current_inference_turn.get()
                    if inference_turn is not None:
                        inference_turn.defer(title)
                    else:
                        task = asyncio.create_task(title())
                        self._compression_tasks.add(task)
                        task.add_done_callback(self._compression_tasks.discard)
        except TimeoutError as exc:
            logger.exception("[audio-chat] stream turn timeout")
            raise AudioTurnError("Sprachverarbeitung abgelaufen") from exc
        finally:
            await self._cleanup_capture(captured)

    @staticmethod
    async def _cleanup_capture(captured: CapturedAudio) -> None:
        captured.path.unlink(missing_ok=True)
        if captured.chunk_directory is not None:
            await asyncio.to_thread(
                shutil.rmtree,
                captured.chunk_directory,
                ignore_errors=True,
            )

    def _persist_and_build_context(
        self,
        transcript: str,
        messages: list[dict[str, str]],
        chat_id: int | None,
        think_mode: bool | str | None = None,
        agent_key: str | None = None,
        model_key: str | None = None,
    ) -> tuple[list[dict[str, str]], int | None]:
        if self._repository is None:
            return [*messages, {"role": "user", "content": transcript}], None

        if chat_id is None:
            call_state = self._call_state_provider() if self._call_state_provider else None
            effective_agent = call_state.agent_key if call_state and call_state.get_status().active else agent_key
            agent = self._repository.get_agent_by_key(effective_agent) if effective_agent else None
            if effective_agent and agent is None:
                raise ValueError(f"Agent {effective_agent} does not exist.")
            chat = self._repository.create_chat_with_message(
                datetime.now().strftime("New %Y-%m-%d %H:%M:%S"),
                "user",
                transcript,
                agent_id=agent.id if agent else None,
                model_key=model_key if model_key is not None else (self._model_key_provider() if self._model_key_provider else None),
                think_mode=think_mode,
            )
            identity = self._context_identity(chat.agent_id)
            context = list(messages)
            context.insert(0, {"role": "system", "content": f"{identity.persona}\n\n{identity.instructions}"})
            return [*context, {"role": "user", "content": transcript}], chat.id

        chat = self._repository.get_chat(chat_id)
        if chat is None:
            raise ValueError(f"Chat {chat_id} does not exist.")
        if chat.compression_error_code is not None:
            raise ValueError(chat.compression_error_code)
        self._repository.add_message(chat_id, "user", transcript)
        messages = self._repository.get_llm_context_messages(chat_id)
        context = build_active_context(
            messages,
            parse_compressed_context(chat.compressed_context),
            chat.compressed_through_seq,
            self._context_identity(chat.agent_id),
            tool_context=self._repository.get_tool_result_context(chat_id, messages),
        )
        return context, chat_id

    def _context_identity(self, agent_id: int | None) -> AgentConfig:
        if agent_id is None:
            raise RuntimeError("Chat has no assigned agent.")
        if self._repository is None:
            raise RuntimeError("Chat repository is not configured.")
        persisted_agent = self._repository.get_agent_by_id(agent_id)
        if persisted_agent is None:
            raise RuntimeError(f"Chat agent id {agent_id} is missing.")
        normalized = persisted_agent.key.casefold()
        agents = self._agents_provider() if self._agents_provider else ()
        configured_agent = next(
            (agent for agent in agents if agent.key.casefold() == normalized),
            None,
        )
        if configured_agent is None:
            raise RuntimeError(
                f"Chat agent '{persisted_agent.key}' is not configured."
            )
        return configured_agent

    def _schedule_compression(self, chat_id: int) -> None:
        if self._repository is None:
            return
        service = self._compression_service or ContextCompressionService(
            self._runtime,
            self._repository,
            self._agents_provider() if self._agents_provider else (),
        )
        task = asyncio.create_task(service.compress_if_needed(chat_id))
        self._compression_tasks.add(task)
        task.add_done_callback(self._compression_tasks.discard)
