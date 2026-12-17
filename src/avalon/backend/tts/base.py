"""Runtime-independent text-to-speech contract."""

from typing import AsyncIterator, Protocol, Literal

DEFAULT_VOICE = "default"

_MAPPINGS = {
    "default": { "tts": "faster_qwen3_tts", "voice": "josie" },
    "annett": { "tts": "faster_qwen3_tts", "voice": "annett_moeller" },
    "gabriele": { "tts": "faster_qwen3_tts", "voice": "gabriele_pietermann" },
    "carina": { "tts": "faster_qwen3_tts", "voice": "carina" },
    "josie": { "tts": "faster_qwen3_tts", "voice": "josie" },
    "dorothea": { "tts": "faster_qwen3_tts", "voice": "dorothea_schupelius" },
    "manfred": { "tts": "faster_qwen3_tts", "voice": "manfred_lehmann" },
    "peter": { "tts": "faster_qwen3_tts", "voice": "peter_flechtner" },
    "fast": { "tts": "faster_qwen3_tts", "voice": "josie" },
    "podcast": { "tts": "faster_qwen3_tts", "voice": "josie" },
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

    def synthesize_streaming(self, text: str, voice: str) -> AsyncIterator[bytes]:
        """Yield complete WAV chunks in synthesis order."""
        ...

    async def unload(self) -> None:
        """Release resources held by the TTS engine."""
        ...
