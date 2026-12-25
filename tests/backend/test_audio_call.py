"""Unit and route-contract tests for the singleton backend audio call."""

import asyncio

import pytest
from fastapi import HTTPException

from avalon.backend.api.routes import audio as audio_routes
import avalon.backend.state as state_module
from avalon.shared.api_schemas import AudioCallStartRequest
from avalon.backend.services.audio_call import AudioCallAlreadyActiveError, AudioCallState


class FakeAudioCallService:
    def __init__(self) -> None:
        self.warmed = False
        self.active_values: list[bool] = []

    async def warm_up_stt(self) -> None:
        self.warmed = True

    async def set_audio_call_active(self, active: bool) -> None:
        self.active_values.append(active)


def test_audio_call_starts_unbound_and_can_bind_its_first_chat() -> None:

    state = AudioCallState()

    assert state.start() == state.get_status().__class__(True, None, False)
    assert state.bind_chat(42) == state.get_status().__class__(True, 42, False)


def test_audio_call_cannot_be_rebound_to_another_chat() -> None:
    state = AudioCallState()
    state.start(42)

    with pytest.raises(RuntimeError, match="already bound"):
        state.bind_chat(43)


def test_audio_call_turn_state_requires_an_active_call() -> None:
    state = AudioCallState()

    with pytest.raises(RuntimeError, match="without an active"):
        state.set_turn_active(True)

    state.start(42)
    assert state.set_turn_active(True).turn_active is True


def test_audio_call_end_clears_everything() -> None:
    state = AudioCallState()
    state.start(42)
    state.set_turn_active(True)

    assert state.end() == state.get_status().__class__(False, None, False)


def test_audio_call_queues_one_text_response_until_companion_consumes_it() -> None:
    state = AudioCallState()
    state.start(42)
    state.set_turn_active(True)
    state.queue_speech("Antwort")

    assert state.get_status().pending_speech == "Antwort"
    assert state.consume_speech() == "Antwort"
    assert state.get_status().pending_speech is None
    assert state.set_turn_active(False).turn_active is False


def test_second_audio_call_is_rejected() -> None:
    state = AudioCallState()
    state.start()

    with pytest.raises(AudioCallAlreadyActiveError):
        state.start()


def test_audio_call_publishes_only_relevant_status_changes() -> None:
    async def scenario() -> None:
        state = AudioCallState()
        queue = state.subscribe()
        try:
            state.start(42)
            await queue.get()

            state.set_turn_active(True)
            await queue.get()
            state.set_turn_active(True)
            with pytest.raises(asyncio.TimeoutError):
                await asyncio.wait_for(queue.get(), timeout=0.01)

            state.queue_speech("Antwort")
            await queue.get()
            assert state.consume_speech() == "Antwort"
            await queue.get()
        finally:
            state.unsubscribe(queue)

    asyncio.run(scenario())


def test_call_routes_expose_and_clear_the_singleton_status(monkeypatch) -> None:
    state = AudioCallState()
    service = FakeAudioCallService()
    monkeypatch.setattr(state_module, "_audio_call_state", state)

    async def warm_up(self) -> None:
        del self

    monkeypatch.setattr(audio_routes.OllamaRuntime, "warm_up", warm_up)

    initial = asyncio.run(audio_routes.get_audio_call_status())
    started = asyncio.run(
        audio_routes.start_audio_call(
            AudioCallStartRequest(chat_id=42),
            service,
        )
    )
    active = asyncio.run(audio_routes.get_audio_call_status())

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            audio_routes.start_audio_call(
                AudioCallStartRequest(),
                service,
            )
        )

    ended = asyncio.run(audio_routes.end_audio_call(service))

    assert initial.model_dump() == {
        "active": False,
        "chat_id": None,
        "turn_active": False,
        "pending_speech": None,
    }
    assert started.model_dump() == {
        "active": True,
        "chat_id": 42,
        "turn_active": False,
        "pending_speech": None,
    }
    assert active == started
    assert exc_info.value.status_code == 409
    assert ended == initial
    assert service.warmed is True
    assert service.active_values == [True, False]


@pytest.mark.asyncio
async def test_ending_bound_call_schedules_title_check(monkeypatch) -> None:
    state = AudioCallState()
    state.start(42)
    monkeypatch.setattr(state_module, "_audio_call_state", state)
    checked = asyncio.Event()
    ids = []

    async def check_title(chat_id: int) -> None:
        ids.append(chat_id)
        checked.set()

    monkeypatch.setattr(audio_routes, "_title_after_call", check_title)
    await audio_routes.end_audio_call(FakeAudioCallService())
    await asyncio.wait_for(checked.wait(), timeout=1)
    assert ids == [42]
