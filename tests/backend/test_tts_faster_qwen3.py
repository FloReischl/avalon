"""Tests for the faster-qwen3-tts adapter."""

from io import BytesIO
import struct
import wave

import httpx
import pytest

from avalon.backend.tts.base import get_tts_engine_name, get_voice_name
from avalon.backend.tts.factory import create_tts_engine
from avalon.backend.tts.faster_qwen3_tts import FasterQwen3TextToSpeech, split_into_chunks


def wav() -> bytes:
    output = BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        target.writeframes(b"\0\0")
    return output.getvalue()


@pytest.mark.asyncio
async def test_stream_reads_partial_http_blocks_and_reports_error(monkeypatch: pytest.MonkeyPatch) -> None:
    audio = wav()
    detail = b"model failed"
    payload = struct.pack("!I", len(audio)) + audio + struct.pack("!II", 0xffffffff, len(detail)) + detail

    class Blocks(httpx.AsyncByteStream):
        async def __aiter__(self):
            for byte in payload:
                yield bytes([byte])

    transport = httpx.MockTransport(lambda request: httpx.Response(200, stream=Blocks()))
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(transport=transport, **kwargs))
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    received = []
    with pytest.raises(RuntimeError, match="model failed"):
        async for chunk in engine._synthesize_chunk("Hallo", "josie"):
            received.append(chunk)
    assert received == [audio]


@pytest.mark.asyncio
async def test_failure_after_audio_does_not_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    calls = []

    async def stream(text: str, voice: str):
        yield wav()
        raise RuntimeError("failed after audio")

    async def docker(*args: str) -> None:
        calls.append(args)

    monkeypatch.setattr(engine, "_synthesize_chunk", stream)
    monkeypatch.setattr(engine, "_docker", docker)
    received = []
    with pytest.raises(RuntimeError, match="failed after audio"):
        async for chunk in engine._synthesize_with_retry("Hallo", "josie"):
            received.append(chunk)
    assert received == [wav()]
    assert calls == []


@pytest.mark.parametrize("key,voice", [
    ("default", "josie"), ("fast", "josie"), ("podcast", "josie"),
    ("josie", "josie"), ("annett", "annett_moeller"),
    ("gabriele", "gabriele_pietermann"), ("luise", "luise_helm"),
])
def test_mappings(key: str, voice: str) -> None:
    assert get_tts_engine_name(key) == "faster_qwen3_tts"
    assert get_voice_name(key) == voice
    assert isinstance(create_tts_engine(get_tts_engine_name(key)), FasterQwen3TextToSpeech)


def test_chunk_limit_and_boundaries() -> None:
    text = "Erster Absatz.\n\n" + "Wort " * 500
    chunks = split_into_chunks(text)
    assert all(len(chunk) <= 2000 for chunk in chunks)
    assert " ".join(chunks) == text.strip().replace("\n\n", " ")
    assert all(len(chunk) <= 2000 for chunk in split_into_chunks("x" * 4001))


@pytest.mark.asyncio
async def test_removes_emojis_before_synthesis(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    calls = []

    async def ready() -> None:
        pass

    async def synthesize(text: str, voice: str):
        calls.append((text, voice))
        yield wav()

    monkeypatch.setattr(engine, "_ensure_ready", ready)
    monkeypatch.setattr(engine, "_synthesize_chunk", synthesize)
    assert (await engine.synthesize("Hallo 🙂 Welt", "default")).startswith(b"RIFF")
    assert calls == [("Hallo  Welt", "josie")]


@pytest.mark.asyncio
async def test_retry_restarts_only_failed_chunk(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    calls = []

    async def ready() -> None:
        calls.append("ready")

    async def docker(*args: str) -> None:
        calls.append(args)

    async def synthesize(text: str, voice: str):
        calls.append((text, voice))
        if calls.count((text, voice)) == 1 and text.startswith("b"):
            raise RuntimeError("failed")
        yield wav()

    monkeypatch.setattr(engine, "_ensure_ready", ready)
    monkeypatch.setattr(engine, "_wait_until_ready", ready)
    monkeypatch.setattr(engine, "_docker", docker)
    monkeypatch.setattr(engine, "_synthesize_chunk", synthesize)
    result = await engine.synthesize("a" * 2000 + "\n\n" + "b" * 100, "fast")
    assert result.startswith(b"RIFF")
    assert calls.count(("a" * 2000, "josie")) == 1
    assert calls.count(("b" * 100, "josie")) == 2
    assert calls.count(("docker", "restart", "avalon-faster-qwen3-tts")) == 1


@pytest.mark.asyncio
async def test_second_failure_is_logged_and_reraised(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    failures = [RuntimeError("first"), RuntimeError("second")]

    async def synthesize(text: str, voice: str):
        raise failures.pop(0)
        yield

    async def done(*args: str) -> None:
        pass

    monkeypatch.setattr(engine, "_synthesize_chunk", synthesize)
    monkeypatch.setattr(engine, "_docker", done)
    monkeypatch.setattr(engine, "_wait_until_ready", done)
    second = failures[1]
    with pytest.raises(RuntimeError) as raised:
        [chunk async for chunk in engine._synthesize_with_retry("Hallo", "josie")]
    assert raised.value is second
    assert "Qwen TTS synthesis failed" in caplog.text


@pytest.mark.asyncio
async def test_container_creation_and_unload(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8001)
    commands = []

    async def absent() -> None:
        return None

    async def running() -> str:
        return "true"

    async def docker(*args: str) -> None:
        commands.append(args)

    async def ready() -> None:
        pass

    monkeypatch.setattr(engine, "_container_status", absent)
    monkeypatch.setattr(engine, "_docker", docker)
    monkeypatch.setattr(engine, "_wait_until_ready", ready)
    await engine._ensure_ready()
    assert commands == [("docker", "run", "--detach", "--volume",
        "/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base:/opt/models/qwen3-tts:ro",
        "--name", "avalon-faster-qwen3-tts", "--gpus", "all", "--publish",
        "127.0.0.1:8001:8000", "avalon-faster-qwen3-tts:latest")]
    monkeypatch.setattr(engine, "_container_status", running)
    await engine.unload()
    assert commands[-1] == ("docker", "stop", "avalon-faster-qwen3-tts")


@pytest.mark.asyncio
async def test_restart_failure_is_logged_and_reraised(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    engine = FasterQwen3TextToSpeech(host="127.0.0.1", port=8000)
    failure = RuntimeError("restart failed")

    async def synthesize(text: str, voice: str):
        raise RuntimeError("synthesis failed")
        yield

    async def restart(*args: str) -> None:
        raise failure

    monkeypatch.setattr(engine, "_synthesize_chunk", synthesize)
    monkeypatch.setattr(engine, "_docker", restart)
    with pytest.raises(RuntimeError) as raised:
        [chunk async for chunk in engine._synthesize_with_retry("Hallo", "josie")]
    assert raised.value is failure
    assert "Qwen TTS synthesis failed" in caplog.text
