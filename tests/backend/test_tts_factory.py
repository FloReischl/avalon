"""Tests for configured TTS engine selection."""

import pytest

from avalon.backend.tts.factory import create_tts_engine
from avalon.backend.tts.faster_qwen3_tts import FasterQwen3TextToSpeech


def test_qwen_engine_can_be_selected() -> None:
    assert isinstance(create_tts_engine("faster_qwen3_tts"), FasterQwen3TextToSpeech)


@pytest.mark.parametrize("engine", ["audio8", "kokoro", "chatterbox", "bogus"])
def test_unsupported_engine_fails(engine: str) -> None:
    with pytest.raises(RuntimeError, match="Unsupported TTS engine configured"):
        create_tts_engine(engine)
