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
from avalon.client import AvalonClient
from avalon.shared.api_schemas import ChatRequest
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


async def _set_qwen(client: AvalonClient) -> None:
    async for _ in client.api.chat.create_response(ChatRequest(message="/llm set qwen")):
        pass


@pytest.mark.asyncio
async def test_llm_set_qwen_uses_its_configured_server() -> None:
    async with AvalonClient(agent_key="default") as client:
        await _set_qwen(client)
        status = await client.api.llm.get()
        qwen = next(llm for llm in load_models_config().llm_models if llm.key == "qwen")

        assert status.active_model == "qwen"
        assert qwen.base_url


@pytest.mark.asyncio
async def test_qwen_runtime_generates_with_its_configured_server() -> None:
    async with AvalonClient(agent_key="default") as client:
        await _set_qwen(client)

    qwen = next(llm for llm in load_models_config().llm_models if llm.key == "qwen")
    state = SimpleNamespace(
        current_llm=qwen,
        llm_switch_active=False,
        begin_llm_inference=lambda: None,
        end_llm_inference=lambda: None,
    )
    response = await OllamaRuntime(lambda: state).generate_text_messages(
        [{"role": "user", "content": "Antworte nur mit bereit."}]
    )

    print(response)
    assert response


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
