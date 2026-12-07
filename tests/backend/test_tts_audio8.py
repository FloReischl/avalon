"""Tests for the Audio8 TTS adapter."""

from io import BytesIO
from types import SimpleNamespace
import wave

import httpx
import pytest

from avalon.backend.tts.audio8 import Audio8TextToSpeech, _combine_wavs, split_into_chunks


def _wav(frames: bytes) -> bytes:
    output = BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        target.writeframes(frames)
    return output.getvalue()


def test_chunking_prefers_boundaries_and_preserves_sentence_punctuation() -> None:
    text = ("Erster Satz. Zweiter Satz.\n\n" + "Wort " * 200).strip()

    chunks = split_into_chunks(text)

    assert all(len(chunk) <= 600 for chunk in chunks)
    assert chunks[0] == "Erster Satz. Zweiter Satz."
    assert " ".join(chunks).replace("  ", " ") == text.replace("\n\n", " ")


def test_chunking_uses_commas_then_spaces_for_overlong_sentence() -> None:
    comma_text = ("a" * 300) + ", " + ("b" * 300) + ", " + ("c" * 300)
    word_text = " ".join(["wort"] * 200)

    assert all(len(chunk) <= 600 for chunk in split_into_chunks(comma_text))
    assert all(len(chunk) <= 600 for chunk in split_into_chunks(word_text))


def test_chunking_preserves_repeated_sentence_and_comma_punctuation() -> None:
    text = ("a" * 590) + ". . " + ("b" * 590) + ", , " + ("c" * 590)

    chunks = split_into_chunks(text)
    punctuation = "".join(character for character in text if character in ".,")

    assert all(len(chunk) <= 600 for chunk in chunks)
    assert "".join(character for chunk in chunks for character in chunk if character in ".,") == punctuation


def test_combine_wavs_merges_samples_into_one_wave() -> None:
    audio = _combine_wavs([_wav(b"\x01\x00"), _wav(b"\x02\x00")])

    with wave.open(BytesIO(audio), "rb") as result:
        assert result.getframerate() == 24000
        assert result.readframes(result.getnframes()) == b"\x01\x00\x02\x00"


@pytest.mark.asyncio
async def test_synthesize_removes_emojis_and_processes_chunks_sequentially(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = Audio8TextToSpeech(host="127.0.0.1", port=8000)
    requests: list[tuple[str, str]] = []

    async def ready() -> None:
        return None

    async def synthesize_chunk(text: str, voice: str) -> bytes:
        requests.append((text, voice))
        return _wav(b"\x00\x00")

    monkeypatch.setattr(engine, "_ensure_ready", ready)
    monkeypatch.setattr(engine, "_synthesize_chunk", synthesize_chunk)

    audio = await engine.synthesize("Hallo 🙂 Welt", "default")

    assert requests == [("Hallo  Welt", "josie")]
    assert audio[:4] == b"RIFF"


@pytest.mark.asyncio
async def test_synthesize_chunk_disables_http_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client_options: list[dict[str, object]] = []

    class FakeClient:
        def __init__(self, **kwargs: object) -> None:
            client_options.append(kwargs)

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> httpx.Response:
            request = httpx.Request("POST", "http://127.0.0.1:8000/synthesize")
            return httpx.Response(200, content=b"audio", request=request)

    monkeypatch.setattr("avalon.backend.tts.audio8.httpx.AsyncClient", FakeClient)

    assert await Audio8TextToSpeech(host="127.0.0.1", port=8000)._synthesize_chunk("Hallo") == b"audio"
    assert client_options == [{"timeout": None}]


@pytest.mark.asyncio
async def test_synthesize_chunk_still_fails_for_http_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        def __init__(self, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> httpx.Response:
            request = httpx.Request("POST", "http://127.0.0.1:8000/synthesize")
            return httpx.Response(500, request=request)

    monkeypatch.setattr("avalon.backend.tts.audio8.httpx.AsyncClient", FakeClient)

    with pytest.raises(RuntimeError, match="Audio8 synthesis request failed"):
        await Audio8TextToSpeech(host="127.0.0.1", port=8000)._synthesize_chunk("Hallo")


@pytest.mark.asyncio
async def test_lifecycle_starts_existing_stopped_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = Audio8TextToSpeech(host="127.0.0.1", port=8000)
    commands: list[tuple[str, ...]] = []

    async def status() -> str | None:
        return "false"

    async def docker(*command: str) -> None:
        commands.append(command)

    async def ready() -> None:
        return None

    monkeypatch.setattr(engine, "_container_status", status)
    monkeypatch.setattr(engine, "_docker", docker)
    monkeypatch.setattr(engine, "_wait_until_ready", ready)

    await engine._ensure_ready()

    assert commands == [("docker", "start", "avalon-audio8")]

@pytest.mark.asyncio
async def test_lifecycle_reuses_running_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = Audio8TextToSpeech(host="192.168.1.4", port=8000)
    commands: list[tuple[str, ...]] = []

    async def status() -> str | None:
        return "true"

    async def docker(*command: str) -> None:
        commands.append(command)

    async def ready() -> None:
        return None

    monkeypatch.setattr(engine, "_container_status", status)
    monkeypatch.setattr(engine, "_docker", docker)
    monkeypatch.setattr(engine, "_wait_until_ready", ready)

    await engine._ensure_ready()

    assert commands == []


@pytest.mark.asyncio
async def test_lifecycle_creates_missing_container_with_gpu_and_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = Audio8TextToSpeech(host="192.168.1.4", port=8000)
    commands: list[tuple[str, ...]] = []

    async def status() -> str | None:
        return None

    async def docker(*command: str) -> None:
        commands.append(command)

    async def ready() -> None:
        return None

    monkeypatch.setattr(engine, "_container_status", status)
    monkeypatch.setattr(engine, "_docker", docker)
    monkeypatch.setattr(engine, "_wait_until_ready", ready)

    await engine._ensure_ready()

    assert commands == [
        (
            "docker", "run", "--detach", "--volume",
            "/var/lib/models/Audio8-TTS-Realistic-0.6b:/opt/models/audio8:ro",
            "--name", "avalon-audio8", "--gpus", "all", "--publish",
            "192.168.1.4:8000:8000", "avalon-audio8:latest",
        )
    ]


@pytest.mark.asyncio
async def test_unload_stops_running_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = Audio8TextToSpeech(host="127.0.0.1", port=8000)
    commands: list[tuple[str, ...]] = []

    async def status() -> str | None:
        return "true"

    async def docker(*command: str) -> None:
        commands.append(command)

    monkeypatch.setattr(engine, "_container_status", status)
    monkeypatch.setattr(engine, "_docker", docker)

    await engine.unload()

    assert commands == [("docker", "stop", "avalon-audio8")]
