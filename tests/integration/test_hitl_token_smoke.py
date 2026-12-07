"""HITL smoke test for bearer-token retrieval from a running Avalon backend."""

import pytest

from avalon.client import AvalonClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not is_hitl_tests_active(),
        reason=HITL_SKIP_REASON,
    ),
]


@pytest.mark.asyncio
async def test_default_agent_bearer_token_is_not_empty() -> None:
    async with AvalonClient(agent_key="default") as client:
        token = await client._get_bearer_token()

    assert isinstance(token, str)
    assert token


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
