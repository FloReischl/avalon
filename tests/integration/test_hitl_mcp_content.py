"""HITL tests for multi-server Ollama model selection.

Prerequisites: Avalon runs with a ``qwen`` model configured in ``models.yaml``;
the configured Qwen Ollama server is reachable and contains that model. Run
manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_llm_switch.py -v -s
"""

from types import SimpleNamespace

import pytest

from avalon.backend.models_config import load_models_config
from avalon.backend.runtime.ollama import OllamaRuntime
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active
from avalon.client import AvalonClient

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_mcp_content_create_audio() -> None:
    pass
    content = "Hallo! 🥰" #"Hallo Flo! Schön, dass du da bist. Heute ist der 7. November 2026."

    async with AvalonClient(agent_key="news") as client:
        await client.mcp.content.create_audio(
            content, "/tmp/avalon/hitl_tests/long_audio.mp3"
        )


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
