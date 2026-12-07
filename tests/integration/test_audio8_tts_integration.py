"""Opt-in real NVIDIA Docker integration test for Audio8."""

import os
import subprocess

import pytest

from avalon.backend.tts.audio8 import Audio8TextToSpeech
from avalon.backend.user_config import initialize_user_config


@pytest.mark.integration
@pytest.mark.asyncio
async def test_audio8_real_synthesis_starts_and_stops_container() -> None:
    if os.environ.get("AVALON_RUN_AUDIO8_TTS_INTEGRATION") != "1":
        pytest.skip("Set AVALON_RUN_AUDIO8_TTS_INTEGRATION=1 to run Audio8 integration.")

    initialize_user_config()
    engine = Audio8TextToSpeech()

    audio = await engine.synthesize("Hallo Flo. Dies ist der Audio8-Integrationstest.")
    assert audio[:4] == b"RIFF"
    assert audio[8:12] == b"WAVE"

    await engine.unload()

    result = subprocess.run(
        ["docker", "container", "inspect", "--format", "{{.State.Running}}", "avalon-audio8"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "false"
