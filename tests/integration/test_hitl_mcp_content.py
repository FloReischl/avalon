"""HITL tests for multi-server Ollama model selection.

Prerequisites: Avalon runs with a ``qwen`` model configured in ``models.yaml``;
the configured Qwen Ollama server is reachable and contains that model. Run
manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_llm_switch.py -v -s
"""

from types import SimpleNamespace
from typing import Literal

import pytest

from avalon.backend.models_config import load_models_config
from avalon.backend.runtime.ollama import OllamaRuntime
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active
from avalon.client import AvalonClient
from avalon.backend.tts.base import _MAPPINGS

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


# @pytest.mark.asyncio
# async def test_create_greetings() -> None:
#     global _MAPPINGS

#     content = "Hallo!"
#     print("")

#     for i in range(10):
#         print(f"turn: {i}")
#         async with AvalonClient(agent_key="news") as client:
#             await client.mcp.content.create_audio(
#                 content, f"/tmp/avalon/annett {i}.mp3", "dorothea"
#             )

    # for voice, _ in _MAPPINGS.items():
    #     print(f"voice: {voice}")
    #     async with AvalonClient(agent_key="news") as client:
    #         await client.mcp.content.create_audio(
    #             content, f"/tmp/avalon/{voice}.mp3", voice
    #         )


@pytest.mark.asyncio
async def test_mcp_content_create_audio() -> None:
    content = "Flo lässt ausrichten: Über Audio kommunizieren heißt ja nicht, selbst reden müssen."

    async with AvalonClient(agent_key="news") as client:
        await client.mcp.content.create_audio(
            content, "/tmp/avalon/hitl_tests/long_audio.mp3", voice="annett"
        )


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
