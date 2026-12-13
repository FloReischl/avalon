"""Tests for TTS synthesis and playback lifecycle."""

import asyncio

import pytest

from avalon.backend.services.tts import TtsBusyError, TtsService


class FakeTextToSpeech:
    def __init__(self) -> None:
        self.synthesized: list[str] = []
        self.voices: list[str] = []
        self.unload_count = 0

    async def synthesize(self, text: str, voice: str) -> bytes:
        self.synthesized.append(text)
        self.voices.append(voice)
        return b"RIFFfake-WAVE"

    async def unload(self) -> None:
        self.unload_count += 1


@pytest.mark.asyncio
async def test_synthesize_returns_audio_and_unique_playback_ids() -> None:
    engine = FakeTextToSpeech()
    service = TtsService(engine)

    first = await service.synthesize("Hallo", "luise")
    second = await service.synthesize("Nochmal", "luise")

    assert first.audio == b"RIFFfake-WAVE"
    assert second.audio == b"RIFFfake-WAVE"
    assert first.playback_id != second.playback_id
    assert engine.synthesized == ["Hallo", "Nochmal"]
    assert engine.voices == ["luise", "luise"]


@pytest.mark.asyncio
async def test_playback_end_unloads_after_idle_timeout() -> None:
    engine = FakeTextToSpeech()
    service = TtsService(
        engine,
        idle_unload_seconds=0.01,
    )

    result = await service.synthesize("Hallo", "luise")
    await service.playback_ended(result.playback_id)

    assert engine.unload_count == 0

    await asyncio.sleep(0.03)

    assert engine.unload_count == 1


@pytest.mark.asyncio
async def test_stale_playback_end_does_not_start_unload_timer() -> None:
    engine = FakeTextToSpeech()
    service = TtsService(
        engine,
        idle_unload_seconds=0.01,
    )

    first = await service.synthesize("Erste Nachricht", "luise")
    second = await service.synthesize("Zweite Nachricht", "luise")

    await service.playback_ended(first.playback_id)
    await asyncio.sleep(0.03)

    assert engine.unload_count == 0

    await service.playback_ended(second.playback_id)
    await asyncio.sleep(0.03)

    assert engine.unload_count == 1


@pytest.mark.asyncio
async def test_new_synthesis_cancels_pending_idle_unload() -> None:
    engine = FakeTextToSpeech()
    service = TtsService(
        engine,
        idle_unload_seconds=0.03,
    )

    first = await service.synthesize("Erste Nachricht", "luise")
    await service.playback_ended(first.playback_id)

    await asyncio.sleep(0.01)
    second = await service.synthesize("Zweite Nachricht", "luise")

    await asyncio.sleep(0.04)

    assert engine.unload_count == 0

    await service.playback_ended(second.playback_id)
    await asyncio.sleep(0.04)

    assert engine.unload_count == 1


@pytest.mark.asyncio
async def test_concurrent_synthesis_is_rejected_instead_of_queued() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    class BlockingTextToSpeech(FakeTextToSpeech):
        async def synthesize(self, text: str, voice: str) -> bytes:
            self.synthesized.append(text)
            started.set()
            await release.wait()
            return b"RIFFfake-WAVE"

    engine = BlockingTextToSpeech()
    service = TtsService(engine)

    first_task = asyncio.create_task(service.synthesize("Erste Nachricht", "luise"))
    await started.wait()

    with pytest.raises(TtsBusyError, match="already active"):
        await service.synthesize("Zweite Nachricht", "luise")

    release.set()
    first = await first_task

    assert first.audio == b"RIFFfake-WAVE"
    assert engine.synthesized == ["Erste Nachricht"]


@pytest.mark.asyncio
async def test_cancelled_request_keeps_synthesis_busy_until_engine_finishes() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    class BlockingTextToSpeech(FakeTextToSpeech):
        async def synthesize(self, text: str, voice: str) -> bytes:
            self.synthesized.append(text)
            started.set()
            await release.wait()
            return b"RIFFfake-WAVE"

    engine = BlockingTextToSpeech()
    service = TtsService(engine)

    cancelled_request = asyncio.create_task(
        service.synthesize("Erste Nachricht", "luise")
    )
    await started.wait()

    cancelled_request.cancel()
    await asyncio.sleep(0)

    with pytest.raises(TtsBusyError, match="already active"):
        await service.synthesize("Zweite Nachricht", "luise")

    release.set()

    with pytest.raises(asyncio.CancelledError):
        await cancelled_request

    result = await service.synthesize("Dritte Nachricht", "luise")

    assert result.audio == b"RIFFfake-WAVE"
    assert engine.synthesized == [
        "Erste Nachricht",
        "Dritte Nachricht",
    ]

@pytest.mark.asyncio
async def test_unload_stops_engine_immediately_on_backend_shutdown() -> None:
    engine = FakeTextToSpeech()
    service = TtsService(engine, idle_unload_seconds=None)

    await service.unload()

    assert engine.unload_count == 1


@pytest.mark.asyncio
async def test_stream_holds_engine_until_closed_and_releases_on_cancel() -> None:
    started = asyncio.Event()
    closed = asyncio.Event()

    class StreamingEngine(FakeTextToSpeech):
        async def synthesize_streaming(self, text: str, voice: str):
            try:
                started.set()
                await asyncio.Event().wait()
                yield b"audio"
            finally:
                closed.set()

    service = TtsService(StreamingEngine())
    result = await service.synthesize_streaming("Hallo", "luise")
    pending = asyncio.create_task(anext(result.audio))
    await started.wait()
    with pytest.raises(TtsBusyError):
        await service.synthesize_streaming("Andere", "luise")
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending
    assert closed.is_set()
    next_result = await service.synthesize_streaming("Andere", "luise")
    next_task = asyncio.create_task(anext(next_result.audio))
    await asyncio.sleep(0)
    next_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await next_task
    await service.unload()


@pytest.mark.asyncio
async def test_stream_completion_waits_for_matching_playback_end() -> None:
    class StreamingEngine(FakeTextToSpeech):
        async def synthesize_streaming(self, text: str, voice: str):
            yield b"one"
            yield b"two"

    engine = StreamingEngine()
    service = TtsService(engine, idle_unload_seconds=0.01)
    result = await service.synthesize_streaming("Hallo", "luise")
    assert [audio async for audio in result.audio] == [b"one", b"two"]
    await service.playback_ended("stale")
    await asyncio.sleep(0.03)
    assert engine.unload_count == 0
    await service.playback_ended(result.playback_id)
    await asyncio.sleep(0.03)
    assert engine.unload_count == 1


@pytest.mark.asyncio
async def test_stream_yields_before_synthesis_finishes() -> None:
    release = asyncio.Event()

    class StreamingEngine(FakeTextToSpeech):
        async def synthesize_streaming(self, text: str, voice: str):
            yield b"first"
            await release.wait()
            yield b"second"

    service = TtsService(StreamingEngine())
    result = await service.synthesize_streaming("Hallo", "luise")
    assert await anext(result.audio) == b"first"
    assert not release.is_set()
    release.set()
    assert await anext(result.audio) == b"second"
    with pytest.raises(StopAsyncIteration):
        await anext(result.audio)
    await service.playback_ended(result.playback_id)
    await service.unload()


@pytest.mark.asyncio
async def test_playback_end_waits_until_stream_releases_engine() -> None:
    release = asyncio.Event()

    class StreamingEngine(FakeTextToSpeech):
        async def synthesize_streaming(self, text: str, voice: str):
            try:
                yield b"first"
                await asyncio.Event().wait()
            finally:
                await release.wait()

    service = TtsService(StreamingEngine())
    result = await service.synthesize_streaming("Hallo", "luise")
    assert await anext(result.audio) == b"first"
    close = asyncio.create_task(result.audio.aclose())
    await asyncio.sleep(0)
    ended = asyncio.create_task(service.playback_ended(result.playback_id))
    await asyncio.sleep(0)
    assert not ended.done()
    release.set()
    await close
    await ended
    assert await service.synthesize("Neue Nachricht", "luise")
    await service.unload()
