"""HITL check for the deployed persistent-memory MCP capabilities.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_memories.py -v -s
"""

import pytest

from avalon_client import AvalonClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_memory_lifecycle_via_mcp() -> None:
    initial_content = (
        "Kenny hat für den Avalon-Memory-Test mit Kennung hitl-memory-lifecycle "
        "einen violetten Regenschirm im Labor abgelegt."
    )
    updated_content = (
        "Kenny hat für den Avalon-Memory-Test mit Kennung hitl-memory-lifecycle "
        "den violetten Regenschirm in den Serverraum gebracht."
    )

    async with AvalonClient(agent_key="test-agent") as client:
        saved = await client.mcp.memories.save_memory(
            initial_content,
            category="hitl-test",
            tags=["kenny", "memory-lifecycle"],
        )
        print(saved)
        memory_id = saved.id
        assert isinstance(memory_id, int)
        assert saved.content == initial_content
        assert saved.category == "hitl-test"
        assert saved.tags == ["kenny", "memory-lifecycle"]
        assert saved.created_at
        assert saved.updated_at

        found = await client.mcp.memories.search_memories(
            "Wo hat Kenny seinen lila Schirm gelassen?", category="hitl-test"
        )
        print(found)
        initial_match = next(memory for memory in found.memories if memory.id == memory_id)
        assert initial_match.content == initial_content

        updated = await client.mcp.memories.update_memory(memory_id, updated_content)
        print(updated)
        assert updated.id == memory_id
        assert updated.content == updated_content
        assert updated.category == saved.category
        assert updated.tags == saved.tags
        assert updated.created_at == saved.created_at
        assert updated.updated_at > saved.updated_at

        found_updated = await client.mcp.memories.search_memories(
            "Wo befindet sich Kennys lila Regenschirm jetzt?", category="hitl-test"
        )
        print(found_updated)
        updated_match = next(
            memory for memory in found_updated.memories if memory.id == memory_id
        )
        assert updated_match.content == updated_content

        deleted = await client.mcp.memories.forget_memory(memory_id)
        print(deleted)
        assert deleted == {"id": memory_id, "deleted": True}

        found_after_deletion = await client.mcp.memories.search_memories(
            "Wo befindet sich Kennys lila Regenschirm jetzt?", category="hitl-test"
        )
        print(found_after_deletion)
        assert memory_id not in {memory.id for memory in found_after_deletion.memories}


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
