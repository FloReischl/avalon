"""Runtime-independent text-to-speech contract."""

from typing import Protocol, Literal

_TTS = "tts"
_AUDIO8 = "audio8"
_KOKORO = "kokoro"
_VOICE = "voice"
_DEFAULT = "default"
_ANNETT = "annet_moeller"
_JOSIE = "josie"
_GABRIELE = "gabriele_pietermann"
_LUISE = "luise_helm"

_MAPPINGS = {
    "default": { _TTS: _AUDIO8, _VOICE: _JOSIE },
    "annett": { _TTS: _AUDIO8, _VOICE: _ANNETT },
    "gabriele": { _TTS: _AUDIO8, _VOICE: _GABRIELE },
    "josie": { _TTS: _AUDIO8, _VOICE: _JOSIE },
    "luise": { _TTS: _AUDIO8, _VOICE: _LUISE },
    "fast": { _TTS: _KOKORO, _VOICE: _DEFAULT },
    "podcast": { _TTS: _AUDIO8, _VOICE: _JOSIE },
    "erotic": { _TTS: _AUDIO8, _VOICE: _ANNETT },
}


def get_tts_engine_name(key) -> str:
    return _MAPPINGS[key][_TTS]

def get_voice_name(key) -> str:
    return _MAPPINGS[key][_VOICE]


class TextToSpeech(Protocol):
    """Synthesize local speech from a completed response."""

    async def synthesize(self, text: str, voice: str) -> bytes:
        """Return synthesized speech as WAV bytes."""
        ...

    async def unload(self) -> None:
        """Release resources held by the TTS engine."""
        ...
