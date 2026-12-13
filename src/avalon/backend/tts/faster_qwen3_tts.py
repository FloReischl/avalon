"""HTTP adapter for the Qwen TTS Docker text-to-speech service."""

from __future__ import annotations

import asyncio
from contextlib import aclosing
from collections.abc import AsyncIterator
from io import BytesIO
import logging
import struct
import subprocess
import time
import wave

import httpx
import regex

from avalon.backend.tts.base import get_voice_name
from avalon.backend.user_config import get_user_config


_EMOJI_PATTERN = regex.compile(
    r"(?:"
    r"\p{Regional_Indicator}{1,2}"
    r"|[0-9#*]\uFE0F?\u20E3"
    r"|\p{Extended_Pictographic}"
    r"(?:\uFE0F|\p{Emoji_Modifier})?"
    r"(?:\u200D\p{Extended_Pictographic}"
    r"(?:\uFE0F|\p{Emoji_Modifier})?)+"
    r"|\p{Extended_Pictographic}\uFE0F"
    r"(?:\p{Emoji_Modifier})?"
    r"|\p{Emoji_Presentation}"
    r"(?:\p{Emoji_Modifier})?"
    r")"
)


def _remove_emojis(text: str) -> str:
    return _EMOJI_PATTERN.sub("", text)


_CONTAINER_NAME = "avalon-faster-qwen3-tts"
_IMAGE_NAME = "avalon-faster-qwen3-tts:latest"
_CONTAINER_PORT = 8000
_MAX_CHUNK_LENGTH = 2000
_READINESS_TIMEOUT_SECONDS = 60
logger = logging.getLogger(__name__)


def _split_text(text: str, separator: str) -> list[str]:
    return [part.strip() for part in text.split(separator) if part.strip()]


def _split_at_boundary(text: str, separator: str) -> list[str]:
    parts = text.split(separator)
    boundaries = [f"{part}{separator}".strip() for part in parts[:-1]]
    if parts[-1].strip():
        boundaries.append(parts[-1].strip())
    return [part for part in boundaries if part]


def _split_long_part(text: str) -> list[str]:
    """Split one oversized text part using the specified boundary priority."""
    if len(text) <= _MAX_CHUNK_LENGTH:
        return [text]

    for separator in (". ", "! ", "? ", ", "):
        parts = _split_at_boundary(text, separator)
        if len(parts) > 1:
            result: list[str] = []
            for part in parts:
                result.extend(_split_long_part(part))
            return result

    words = text.split()
    chunks: list[str] = []
    current = ""
    for word in words:
        if len(word) > _MAX_CHUNK_LENGTH:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(word[i:i + _MAX_CHUNK_LENGTH] for i in range(0, len(word), _MAX_CHUNK_LENGTH))
            continue
        if current and len(current) + 1 + len(word) > _MAX_CHUNK_LENGTH:
            chunks.append(current)
            current = word
        elif current:
            current = f"{current} {word}"
        else:
            current = word
    if current:
        chunks.append(current)
    return chunks


def split_into_chunks(text: str) -> list[str]:
    """Return ordered Qwen TTS chunks, preferring paragraphs and sentences."""
    parts: list[str] = []
    for paragraph in _split_text(text, "\n\n"):
        parts.extend(_split_long_part(paragraph))

    chunks: list[str] = []
    current = ""
    for part in parts:
        if current and len(current) + 1 + len(part) > _MAX_CHUNK_LENGTH:
            chunks.append(current)
            current = part
        elif current:
            current = f"{current} {part}"
        else:
            current = part
    if current:
        chunks.append(current)
    return chunks


def _combine_wavs(wavs: list[bytes]) -> bytes:
    if not wavs:
        raise RuntimeError("Qwen TTS produced no audio.")

    output = BytesIO()
    parameters: tuple[int, int, int, str, str] | None = None
    frames: list[bytes] = []
    try:
        for audio in wavs:
            with wave.open(BytesIO(audio), "rb") as source:
                current = source.getparams()
                if parameters is None:
                    parameters = current
                elif current[:3] != parameters[:3]:
                    raise RuntimeError("Qwen TTS WAV responses have incompatible formats.")
                frames.append(source.readframes(source.getnframes()))

        with wave.open(output, "wb") as target:
            assert parameters is not None
            target.setparams(parameters)
            for chunk_frames in frames:
                target.writeframes(chunk_frames)
    except wave.Error as error:
        raise RuntimeError("Qwen TTS returned invalid WAV audio.") from error
    return output.getvalue()


class FasterQwen3TextToSpeech:
    """Generate speech through the locally managed Qwen TTS container."""

    def __init__(self, *, host: str | None = None, port: int | None = None) -> None:
        self._host = host
        self._port = port

    async def synthesize(self, text: str, voice: str) -> bytes:
        return _combine_wavs([chunk async for chunk in self.synthesize_streaming(text, voice)])

    async def synthesize_streaming(self, text: str, voice: str) -> AsyncIterator[bytes]:
        text = _remove_emojis(text)
        if not text.strip():
            raise ValueError("TTS text must not be empty.")

        chunks = split_into_chunks(text)
        if not chunks:
            raise ValueError("TTS text must not be empty.")

        voice_name = get_voice_name(voice)

        await self._ensure_ready()
        for chunk in chunks:
            async with aclosing(self._synthesize_with_retry(chunk, voice_name)) as stream:
                async for audio in stream:
                    yield audio

    async def _synthesize_with_retry(self, text: str, voice: str) -> AsyncIterator[bytes]:
        emitted = False
        try:
            async with aclosing(self._synthesize_chunk(text, voice)) as stream:
                async for audio in stream:
                    emitted = True
                    yield audio
        except Exception:
            logger.exception("Qwen TTS synthesis failed")
            if emitted:
                raise
            try:
                await self._docker("docker", "restart", _CONTAINER_NAME)
                await self._wait_until_ready()
                async with aclosing(self._synthesize_chunk(text, voice)) as stream:
                    async for audio in stream:
                        yield audio
            except Exception:
                logger.exception("Qwen TTS synthesis failed after container restart")
                raise

    async def unload(self) -> None:
        if await self._container_status() == "true":
            await self._docker("docker", "stop", _CONTAINER_NAME)

    async def _ensure_ready(self) -> None:
        status = await self._container_status()
        if status == "true":
            pass
        elif status == "false":
            await self._docker("docker", "start", _CONTAINER_NAME)
        else:
            host, port = self._address()
            await self._docker(
                "docker", "run", "--detach", "--volume",
                "/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base:/opt/models/qwen3-tts:ro",
                "--name", _CONTAINER_NAME, "--gpus", "all", "--publish",
                f"{host}:{port}:{_CONTAINER_PORT}", _IMAGE_NAME,
            )
        await self._wait_until_ready()

    async def _container_status(self) -> str | None:
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["docker", "container", "inspect", "--format", "{{.State.Running}}", _CONTAINER_NAME],
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as error:
            raise RuntimeError("Docker CLI is unavailable.") from error
        if result.returncode == 0:
            return result.stdout.strip()
        if "No such container" in result.stderr:
            return None
        raise RuntimeError(f"Unable to inspect Qwen TTS container: {result.stderr.strip()}")

    async def _docker(self, *command: str) -> None:
        try:
            await asyncio.to_thread(
                subprocess.run, list(command), check=True, capture_output=True, text=True
            )
        except FileNotFoundError as error:
            raise RuntimeError("Docker CLI is unavailable.") from error
        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                f"Qwen TTS Docker command failed: {error.stderr.strip() or error.stdout.strip()}"
            ) from error

    def _address(self) -> tuple[str, int]:
        if self._host is None or self._port is None:
            config = get_user_config().tts.faster_qwen3_tts
            return config.host, config.port
        return self._host, self._port

    def _url(self, path: str) -> str:
        host, port = self._address()
        return f"http://{host}:{port}{path}"

    async def _wait_until_ready(self) -> None:
        deadline = time.monotonic() + _READINESS_TIMEOUT_SECONDS
        async with httpx.AsyncClient() as client:
            while time.monotonic() < deadline:
                try:
                    response = await client.get(self._url("/health"), timeout=1)
                    if response.status_code == 200:
                        return
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(1)
        raise RuntimeError("Qwen TTS container did not become ready within 60 seconds.")

    async def _synthesize_chunk(self, text: str, voice: str = "default") -> AsyncIterator[bytes]:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", self._url("/synthesize_streaming"), json={"text": text, "voice": voice}) as response:
                if response.is_error:
                    detail = (await response.aread()).decode("utf-8", errors="replace")
                    raise RuntimeError(f"Qwen TTS HTTP {response.status_code}: {detail}")
                iterator = response.aiter_bytes()
                buffer = bytearray()
                received_audio = False

                async def read_exact(size: int) -> bytes:
                    while len(buffer) < size:
                        try:
                            buffer.extend(await anext(iterator))
                        except StopAsyncIteration:
                            raise RuntimeError("Qwen TTS stream ended unexpectedly.") from None
                    data = bytes(buffer[:size])
                    del buffer[:size]
                    return data

                while True:
                    size = struct.unpack("!I", await read_exact(4))[0]
                    if size == 0:
                        if not received_audio:
                            raise RuntimeError("Qwen TTS returned empty audio.")
                        return
                    if size == 0xFFFFFFFF:
                        detail_size = struct.unpack("!I", await read_exact(4))[0]
                        detail = (await read_exact(detail_size)).decode("utf-8", errors="replace")
                        raise RuntimeError(f"Qwen TTS synthesis failed: {detail}")
                    audio = await read_exact(size)
                    received_audio = True
                    yield audio
