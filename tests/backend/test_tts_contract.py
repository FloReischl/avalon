"""Tests for the local TTS HTTP contract."""

import asyncio
import struct
from types import SimpleNamespace
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from avalon.backend.api.routes.tts import get_tts_service
from avalon.backend.api.routes.chats import get_authorization_repository
from avalon.backend.main import create_app
from avalon.backend.mcp.security import bearer_token_for_agent
from avalon.backend.services.tts import TtsBusyError, TtsResult, TtsStreamResult


class FakeTtsService:
    def __init__(self) -> None:
        self.received_text: str | None = None
        self.received_voice: str | None = None
        self.ended_playback_id: str | None = None
        self.error: Exception | None = None

    async def synthesize(self, text: str, voice: str) -> TtsResult:
        self.received_text = text
        self.received_voice = voice
        if self.error is not None:
            raise self.error

        return TtsResult(
            playback_id="playback-123",
            audio=b"RIFFfake-WAVE",
        )

    async def playback_ended(self, playback_id: str) -> None:
        self.ended_playback_id = playback_id

    async def synthesize_streaming(self, text: str, voice: str) -> TtsStreamResult:
        self.received_text = text
        self.received_voice = voice
        if self.error is not None and isinstance(self.error, TtsBusyError):
            raise self.error

        async def chunks():
            yield b"one"
            if self.error is not None:
                raise self.error
            yield b"two"

        return TtsStreamResult(playback_id="playback-123", audio=chunks())


def request(
    method: str,
    path: str,
    service: FakeTtsService,
    **kwargs,
):
    async def send_request():
        application = create_app()
        application.dependency_overrides[get_tts_service] = lambda: service
        application.dependency_overrides[get_authorization_repository] = lambda: SimpleNamespace(
            get_agent_by_id=lambda agent_id: SimpleNamespace(key={1: "first", 2: "second"}[agent_id]) if agent_id in (1, 2) else None
        )

        transport = ASGITransport(app=application)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            headers = kwargs.pop("headers", {})
            headers.setdefault("Authorization", f"Bearer {bearer_token_for_agent(1)}")
            state = SimpleNamespace(get_agent=lambda key: SimpleNamespace(audio=SimpleNamespace(voice={"first": "josie", "second": "gabriele"}[key])))
            with patch("avalon.backend.api.routes.tts.get_avalon_state", return_value=state):
                return await client.request(method, path, headers=headers, **kwargs)

    return asyncio.run(send_request())


def test_tts_returns_wav_and_playback_id() -> None:
    service = FakeTtsService()

    response = request(
        "POST",
        "/api/v1/tts",
        service,
        json={"text": "Hallo Flo"},
        headers={"Origin": "http://192.168.178.60:5173"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.headers["x-avalon-tts-playback-id"] == "playback-123"
    assert (
        "X-Avalon-TTS-Playback-ID"
        in response.headers["access-control-expose-headers"]
    )
    assert response.content == b"RIFFfake-WAVE"
    assert service.received_text == "Hallo Flo"
    assert service.received_voice == "josie"


def test_tts_uses_message_agent_instead_of_bearer_agent() -> None:
    service = FakeTtsService()
    response = request("POST", "/api/v1/tts", service, json={"text": "Hallo", "agent_id": 2})
    assert response.status_code == 200
    assert service.received_voice == "gabriele"


def test_tts_rejects_unknown_message_agent() -> None:
    response = request("POST", "/api/v1/tts", FakeTtsService(), json={"text": "Hallo", "agent_id": 99})
    assert response.status_code == 404


def test_tauri_production_origin_can_access_tts() -> None:
    response = request(
        "POST",
        "/api/v1/tts",
        FakeTtsService(),
        json={"text": "Hallo Flo"},
        headers={"Origin": "tauri://localhost"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "tauri://localhost"


def test_playback_end_is_forwarded_to_service() -> None:
    service = FakeTtsService()

    response = request(
        "POST",
        "/api/v1/tts/playback-ended",
        service,
        json={"playback_id": "playback-123"},
    )

    assert response.status_code == 204
    assert service.ended_playback_id == "playback-123"


def test_tts_reports_synthesis_failure_without_internal_details() -> None:
    service = FakeTtsService()
    service.error = RuntimeError("GPU exploded spectacularly")

    response = request(
        "POST",
        "/api/v1/tts",
        service,
        json={"text": "Hallo Flo"},
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Speech synthesis failed.",
    }


def test_tts_reports_busy_synthesis_as_conflict() -> None:
    service = FakeTtsService()
    service.error = TtsBusyError("already active")

    response = request(
        "POST",
        "/api/v1/tts",
        service,
        json={"text": "Hallo Flo"},
    )

    assert response.status_code == 409


def test_streaming_tts_frames_audio_and_preserves_playback_id() -> None:
    service = FakeTtsService()
    response = request("POST", "/api/v1/tts/streaming", service, json={"text": "Hallo", "agent_id": 2})
    assert response.status_code == 200
    assert response.headers["x-avalon-tts-playback-id"] == "playback-123"
    assert response.content == struct.pack("!I", 3) + b"one" + struct.pack("!I", 3) + b"two" + struct.pack("!I", 0)
    assert service.received_voice == "gabriele"


def test_streaming_tts_frames_errors_after_audio() -> None:
    service = FakeTtsService()
    service.error = RuntimeError("GPU failure")
    response = request("POST", "/api/v1/tts/streaming", service, json={"text": "Hallo"})
    detail = b"RuntimeError: GPU failure"
    assert response.status_code == 200
    assert response.content == struct.pack("!I", 3) + b"one" + struct.pack("!II", 0xffffffff, len(detail)) + detail


def test_streaming_tts_rejects_busy_engine() -> None:
    service = FakeTtsService()
    service.error = TtsBusyError("busy")
    response = request("POST", "/api/v1/tts/streaming", service, json={"text": "Hallo"})
    assert response.status_code == 409
