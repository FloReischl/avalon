"""Configured local text-to-speech engine selection."""

import logging

from avalon.backend.config import settings
from avalon.backend.tts.audio8 import Audio8TextToSpeech
from avalon.backend.tts.base import TextToSpeech
from avalon.backend.tts.chatterbox import ChatterboxTextToSpeech
from avalon.backend.tts.faster_qwen3_tts import FasterQwen3TextToSpeech
from avalon.backend.tts.kokoro import KokoroTextToSpeech


logger = logging.getLogger(__name__)


def create_tts_engine(engine_name: str | None = None) -> TextToSpeech:
    """Create the configured process-local TTS engine."""
    selected = engine_name or settings.tts_engine

    if selected == "faster_qwen3_tts":
        return FasterQwen3TextToSpeech()

    if selected == "kokoro":
        return KokoroTextToSpeech()

    if selected == "chatterbox":
        return ChatterboxTextToSpeech()

    if selected == "audio8":
        return Audio8TextToSpeech()

    message = (
        f"Unsupported TTS engine configured: {selected!r}; "
        "expected 'faster_qwen3_tts', 'kokoro', 'chatterbox', or 'audio8'."
    )
    logger.critical(message)
    raise RuntimeError(message)
