"""HITL check for the deployed chat-search endpoint.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_hitl_chat_search.py -v -s
"""

import pytest

from hitl_client import HITLTestClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_chat_search_returns_a_valid_response() -> None:
    async with HITLTestClient(agent_key="default") as client:
        response = await client.get("/api/v1/chats/search", params={"q": "Avalon"})

    assert response.status_code == 200
    body = response.json()
    print(body)
    assert isinstance(body["total"], int)
    assert isinstance(body["results"], list)
    assert body["total"] == len(body["results"])
    for result in body["results"]:
        assert isinstance(result["chat_id"], int)
        assert isinstance(result["title"], str)
        assert result["snippet"] is None or isinstance(result["snippet"], str)
        assert result["last_message_at"] is None or isinstance(result["last_message_at"], str)


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
