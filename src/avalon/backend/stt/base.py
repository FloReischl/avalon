"""Shared speech-to-text service contract."""

from pathlib import Path
from typing import Protocol


class SttService(Protocol):
    async def warm_up(self) -> None: ...

    async def transcribe(self, audio_path: Path) -> str: ...

    async def set_audio_call_active(self, active: bool) -> None: ...

    async def unload(self) -> None: ...
