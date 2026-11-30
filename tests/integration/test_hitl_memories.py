"""HITL check for the deployed persistent-memory MCP capabilities.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_memories.py -v -s
"""

import pytest

from hitl_client import HITLTestClient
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

    async with HITLTestClient(agent_key="test-agent") as client:
        saved = await client.call_tool_json(
            "memories.save_memory",
            {
                "content": initial_content,
                "category": "hitl-test",
                "tags": ["kenny", "memory-lifecycle"],
            },
        )
        print(saved)
        assert isinstance(saved, dict)
        memory_id = saved["id"]
        assert isinstance(memory_id, int)
        assert saved["content"] == initial_content
        assert saved["category"] == "hitl-test"
        assert saved["tags"] == ["kenny", "memory-lifecycle"]
        assert saved["created_at"]
        assert saved["updated_at"]

        found = await client.call_tool_json(
            "memories.search_memories",
            {
                "query": "Wo hat Kenny seinen lila Schirm gelassen?",
                "category": "hitl-test",
            },
        )
        print(found)
        assert isinstance(found, dict)
        initial_match = next(memory for memory in found["memories"] if memory["id"] == memory_id)
        assert initial_match["content"] == initial_content

        updated = await client.call_tool_json(
            "memories.update_memory", {"id": memory_id, "content": updated_content}
        )
        print(updated)
        assert isinstance(updated, dict)
        assert updated["id"] == memory_id
        assert updated["content"] == updated_content
        assert updated["category"] == saved["category"]
        assert updated["tags"] == saved["tags"]
        assert updated["created_at"] == saved["created_at"]
        assert updated["updated_at"] > saved["updated_at"]

        found_updated = await client.call_tool_json(
            "memories.search_memories",
            {
                "query": "Wo befindet sich Kennys lila Regenschirm jetzt?",
                "category": "hitl-test",
            },
        )
        print(found_updated)
        assert isinstance(found_updated, dict)
        updated_match = next(
            memory for memory in found_updated["memories"] if memory["id"] == memory_id
        )
        assert updated_match["content"] == updated_content

        deleted = await client.call_tool_json("memories.forget_memory", {"id": memory_id})
        print(deleted)
        assert deleted == {"id": memory_id, "deleted": True}

        found_after_deletion = await client.call_tool_json(
            "memories.search_memories",
            {
                "query": "Wo befindet sich Kennys lila Regenschirm jetzt?",
                "category": "hitl-test",
            },
        )
        print(found_after_deletion)
        assert isinstance(found_after_deletion, dict)
        assert memory_id not in {memory["id"] for memory in found_after_deletion["memories"]}


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
