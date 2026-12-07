"""HITL check for the deployed chat-search endpoint.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_hitl_chat_search.py -v -s
"""

import pytest

from avalon_client import AvalonClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_chat_search_returns_a_valid_response() -> None:
    async with AvalonClient(agent_key="default") as client:
        response = await client.api.chats.search(q="Avalon")

    print(response)
    assert isinstance(response.total, int)
    assert isinstance(response.results, list)
    assert response.total == len(response.results)
    for result in response.results:
        assert isinstance(result.chat_id, int)
        assert isinstance(result.title, str)
        assert result.snippet is None or isinstance(result.snippet, str)
        assert result.last_message_at is None or result.last_message_at.isoformat()


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
