"""Tests for streaming Whisper-to-text orchestration."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from avalon.backend.audio.capture import CapturedAudio
from avalon.backend.services.audio_text_chat import (
    AudioTextChatService,
    AudioTurnError,
    _StreamingTranscription,
)
from avalon.backend.stt.whisper import AudioChunk


class FakeStt:
    def __init__(self, responses=None, error=None) -> None:
        self.responses = responses or {}
        self.error = error
        self.calls: list[Path] = []
        self.active = self.maximum_active = 0
        self.warmed = False

    async def warm_up(self) -> None:
        self.warmed = True

    async def transcribe(self, path: Path) -> str:
        self.calls.append(path)
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        try:
            await asyncio.sleep(0)
            if self.error is not None:
                raise self.error
            return self.responses[path.name]
        finally:
            self.active -= 1


class BlockingStt(FakeStt):
    def __init__(self) -> None:
        super().__init__()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def transcribe(self, path: Path) -> str:
        del path
        self.entered.set()
        await self.release.wait()
        return "Text"


class BlockingWarmupStt(FakeStt):
    def __init__(self) -> None:
        super().__init__()
        self.warmup_started = asyncio.Event()
        self.release_warmup = asyncio.Event()

    async def warm_up(self) -> None:
        self.warmup_started.set()
        await self.release_warmup.wait()


class FakeRecorder:
    def __init__(self, captured: CapturedAudio | None = None) -> None:
        self.captured = captured
        self.started = self.aborted = False
        self.chunk_sink = None

    async def start(self, chunk_sink) -> None:
        self.started = True
        self.chunk_sink = chunk_sink

    async def stop(self) -> CapturedAudio:
        assert self.captured is not None
        return self.captured

    async def abort(self) -> None:
        self.aborted = True


class FakeRuntime:
    def __init__(self) -> None:
        self.contexts: list[list[dict[str, str]]] = []
        self.think_modes: list[bool | None] = []

    def generate_text_stream(self, messages, *, think=None):
        self.contexts.append(messages)
        self.think_modes.append(think)

        async def generate():
            yield "Ant"
            yield "wort"

        return generate()


DEFAULT_AGENT = SimpleNamespace(
    key="default",
    persona="Du bist Frieda.",
    instructions="Antworte kurz.",
)


class FakeRepository:
    def __init__(self) -> None:
        self.created: list[tuple[str, str, str]] = []
        self.messages: list[tuple[int, str, str]] = []

    def create_chat_with_message(self, title, role, content, **kwargs):
        self.created.append((title, role, content))
        self.creation_settings = kwargs
        return SimpleNamespace(id=7, agent_id=kwargs.get("agent_id") or 1)

    def get_agent_by_key(self, agent_key):
        return SimpleNamespace(id=2 if agent_key == "other" else 1, key=agent_key)

    def add_message(self, chat_id, role, content) -> None:
        self.messages.append((chat_id, role, content))

    def get_agent_by_id(self, agent_id):
        return SimpleNamespace(id=agent_id, key="other" if agent_id == 2 else "default")


class FakeCompressionService:
    async def compress_if_needed(self, chat_id: int) -> None:
        del chat_id


def chunk(name: str) -> AudioChunk:
    return AudioChunk(Path(name), 0.0, 10.0)


def captured(tmp_path: Path) -> CapturedAudio:
    path = tmp_path / "recording.wav"
    path.write_bytes(b"temporary wav")
    directory = tmp_path / "chunks"
    directory.mkdir()
    (directory / "whisper-chunk-000.wav").write_bytes(b"chunk")
    return CapturedAudio(path, 10.0, 16_000, 1, directory)


def test_empty_transcript_is_a_defined_audio_turn_error() -> None:
    assert str(AudioTurnError("Keine Sprache erkannt")) == "Keine Sprache erkannt"


@pytest.mark.asyncio
async def test_streaming_transcription_merges_serially() -> None:
    stt = FakeStt({
        "first.wav": "Hallo Welt,",
        "second.wav": "welt, das ist Avalon",
    })
    transcription = _StreamingTranscription(stt, asyncio.Queue())
    transcription.start()
    await transcription.enqueue(chunk("first.wav"))
    await transcription.enqueue(chunk("second.wav"))

    assert await transcription.finish() == "Hallo Welt, das ist Avalon"
    assert [path.name for path in stt.calls] == ["first.wav", "second.wav"]
    assert stt.maximum_active == 1


@pytest.mark.asyncio
async def test_chunk_failure_fails_the_complete_turn() -> None:
    transcription = _StreamingTranscription(
        FakeStt(error=RuntimeError("Whisper unavailable")),
        asyncio.Queue(),
    )
    transcription.start()
    await transcription.enqueue(chunk("failed.wav"))

    with pytest.raises(AudioTurnError, match="fehlgeschlagen"):
        await transcription.finish()


@pytest.mark.asyncio
async def test_finish_times_out_when_the_queue_cannot_drain(monkeypatch) -> None:
    stt = BlockingStt()
    transcription = _StreamingTranscription(stt, asyncio.Queue())
    transcription.start()
    await transcription.enqueue(chunk("blocked.wav"))
    await stt.entered.wait()
    monkeypatch.setattr(
        "avalon.backend.services.audio_text_chat.STT_COMPLETION_TIMEOUT_SECONDS",
        0.01,
    )

    with pytest.raises(AudioTurnError, match="abgelaufen"):
        await transcription.finish()

    await transcription.cancel()


@pytest.mark.asyncio
async def test_ptt_starts_capture_and_warms_whisper_without_waiting() -> None:
    recorder = FakeRecorder()
    stt = BlockingWarmupStt()
    service = AudioTextChatService(recorder, object(), stt=stt)

    await service.start_recording()
    await asyncio.wait_for(stt.warmup_started.wait(), timeout=0.1)

    assert recorder.started is True
    assert recorder.chunk_sink is not None

    # start_recording returned although Whisper warm-up is still blocked.
    assert stt.release_warmup.is_set() is False

    stt.release_warmup.set()
    await service.abort_recording()
    assert recorder.aborted is True


@pytest.mark.asyncio
async def test_chunk_failure_never_calls_llm_or_persists(tmp_path: Path) -> None:
    recorder = FakeRecorder(captured(tmp_path))
    runtime = FakeRuntime()
    repository = FakeRepository()
    service = AudioTextChatService(
        recorder,
        runtime,
        repository,
        stt=FakeStt(error=RuntimeError("Whisper unavailable")),
    )

    await service.start_recording()
    await recorder.chunk_sink(chunk("failed.wav"))

    with pytest.raises(AudioTurnError, match="fehlgeschlagen"):
        async for _event in service.stream_response_with_transcription([]):
            pass

    assert runtime.contexts == []
    assert repository.created == []
    assert repository.messages == []


@pytest.mark.asyncio
async def test_final_transcript_precedes_llm_and_persistence(tmp_path: Path) -> None:
    recorder = FakeRecorder(captured(tmp_path))
    runtime = FakeRuntime()
    repository = FakeRepository()
    service = AudioTextChatService(
        recorder,
        runtime,
        repository,
        agents_provider=lambda: (DEFAULT_AGENT,),
        compression_service=FakeCompressionService(),
        stt=FakeStt({"final.wav": "Mein finaler Text"}),
    )

    await service.start_recording()
    await recorder.chunk_sink(chunk("final.wav"))
    events = [
        event
        async for event in service.stream_response_with_transcription([])
    ]

    assert [(event.kind, event.text) for event in events] == [
        ("transcript", "Mein finaler Text"),
        ("chat", "7"),
        ("assistant", "Ant"),
        ("assistant", "wort"),
        ("assistant_done", ""),
    ]
    assert repository.created[0][1:] == ("user", "Mein finaler Text")
    assert repository.messages == [(7, "assistant", "Antwort")]
    assert runtime.contexts == [
        [
            {
                "role": "system",
                "content": "Du bist Frieda.\n\nAntworte kurz.",
            },
            {"role": "user", "content": "Mein finaler Text"},
        ],
    ]

    for _ in range(20):
        if not (
            (tmp_path / "recording.wav").exists()
            or (tmp_path / "chunks").exists()
        ):
            break
        await asyncio.sleep(0.01)

    assert not (tmp_path / "recording.wav").exists()
    assert not (tmp_path / "chunks").exists()


@pytest.mark.asyncio
async def test_successful_audio_turn_persists_model_settings(tmp_path: Path) -> None:
    from unittest.mock import Mock

    repository = FakeRepository()
    repository.add_message = Mock()
    service = AudioTextChatService(
        FakeRecorder(), FakeRuntime(), repository,
        agents_provider=lambda: (DEFAULT_AGENT,),
        compression_service=FakeCompressionService(),
        model_key_provider=lambda: "qwen",
    )
    _ = [event async for event in service._stream_turn(
        captured(tmp_path), [], None, transcript="Hallo", think_mode=None,
    )]
    repository.add_message.assert_called_once_with(
        7, "assistant", "Antwort", model_key="qwen", think_mode=None,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("active_call", [True, False])
async def test_auto_audio_uses_transcript_and_does_not_persist_decision(tmp_path, monkeypatch, active_call):
    from unittest.mock import AsyncMock, Mock
    from avalon.backend.services import audio_text_chat as audio_module
    from avalon.backend.services.audio_call import AudioCallState

    repository = FakeRepository()
    repository.get_text_messages = Mock(return_value=[
        SimpleNamespace(role="user", content="Plan erstellen"),
        SimpleNamespace(role="assistant", content="Der Plan"),
        SimpleNamespace(role="user", content="Umsetzen"),
    ])
    repository.add_message = Mock()
    decide = AsyncMock(return_value=True)
    monkeypatch.setattr(audio_module, "get_models_config", lambda: None)
    monkeypatch.setattr(audio_module, "ThinkModeDecision", lambda _: SimpleNamespace(decide=decide))
    call = AudioCallState()
    if active_call:
        call.start(None, "auto")
    runtime = FakeRuntime()
    service = AudioTextChatService(
        FakeRecorder(), runtime, repository, agents_provider=lambda: (DEFAULT_AGENT,),
        compression_service=FakeCompressionService(), model_key_provider=lambda: "qwen",
        call_state_provider=lambda: call,
    )
    _ = [event async for event in service._stream_turn(
        captured(tmp_path), [], None, transcript="Umsetzen", think_mode="auto",
    )]
    if active_call:
        decide.assert_not_awaited()
        repository.get_text_messages.assert_not_called()
    else:
        decide.assert_awaited_once_with("Umsetzen", ("Plan erstellen", "Der Plan"))
    assert runtime.think_modes == [not active_call]
    assert repository.creation_settings["think_mode"] is None
    repository.add_message.assert_called_once_with(
        7, "assistant", "Antwort", model_key="qwen", think_mode=None, preserve_think_mode=True,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [True, False])
async def test_audio_call_keeps_explicit_think_mode(tmp_path, monkeypatch, mode):
    from unittest.mock import Mock
    from avalon.backend.services import audio_text_chat as audio_module
    from avalon.backend.services.audio_call import AudioCallState

    repository = FakeRepository()
    repository.add_message = Mock()
    call = AudioCallState()
    call.start(None, mode)
    runtime = FakeRuntime()
    service = AudioTextChatService(
        FakeRecorder(), runtime, repository, agents_provider=lambda: (DEFAULT_AGENT,),
        compression_service=FakeCompressionService(), model_key_provider=lambda: "qwen",
        call_state_provider=lambda: call,
    )
    decision = Mock()
    monkeypatch.setattr(audio_module, "ThinkModeDecision", decision)
    _ = [event async for event in service._stream_turn(
        captured(tmp_path), [], None, transcript="Hallo", think_mode=mode,
    )]
    decision.assert_not_called()
    assert runtime.think_modes == [mode]


@pytest.mark.asyncio
async def test_new_audio_chat_persists_call_selection(tmp_path: Path) -> None:
    from avalon.backend.services.audio_call import AudioCallState

    repository = FakeRepository()
    call = AudioCallState()
    call.start(None, False, "other")
    runtime = FakeRuntime()
    service = AudioTextChatService(
        FakeRecorder(), runtime, repository,
        agents_provider=lambda: (DEFAULT_AGENT, SimpleNamespace(key="other", persona="Andere", instructions="Kurz")),
        compression_service=FakeCompressionService(),
        model_key_provider=lambda: "qwen",
        call_state_provider=lambda: call,
    )
    from unittest.mock import Mock
    repository.add_message = Mock()
    _ = [event async for event in service._stream_turn(
        captured(tmp_path), [], None, transcript="Hallo", think_mode=False,
    )]
    assert repository.creation_settings == {"agent_id": 2, "model_key": "qwen", "think_mode": False}
    assert runtime.think_modes == [False]
