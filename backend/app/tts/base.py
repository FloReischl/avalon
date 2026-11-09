"""Runtime-independent text-to-speech contract."""

from typing import Protocol, Literal

DEFAULT_VOICE = "default"

_MAPPINGS = {
    "default": { "tts": "audio8", "voice": "josie" },
    "annett": { "tts": "audio8", "voice": "annett_moeller" },
    "gabriele": { "tts": "audio8", "voice": "gabriele_pietermann" },
    "josie": { "tts": "audio8", "voice": "josie" },
    "luise": { "tts": "audio8", "voice": "luise_helm" },
    "fast": { "tts": "kokoro", "voice": DEFAULT_VOICE },
    "podcast": { "tts": "audio8", "voice": "josie" },
    "erotic": { "tts": "audio8", "voice": "annett_moeller" },
}


def get_tts_engine_name(key) -> str:
    return _MAPPINGS[key]["tts"]

def get_voice_name(key) -> str:
    return _MAPPINGS[key]["voice"]


class TextToSpeech(Protocol):
    """Synthesize local speech from a completed response."""

    async def synthesize(self, text: str, voice: str) -> bytes:
        """Return synthesized speech as WAV bytes."""
        ...

    async def unload(self) -> None:
        """Release resources held by the TTS engine."""
        ...
