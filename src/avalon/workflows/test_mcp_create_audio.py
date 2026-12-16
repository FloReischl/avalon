# """HITL check for the deployed chat-search endpoint.

# Run manually with:
#     AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
#       ./.venv/bin/python -m pytest tests/integration/test_hitl_chat_search.py -v -s
# """

# import pytest

# import sys
# from pathlib import Path

# sys.path.insert(0, str(Path(__file__).parents[1] / "tests/integration"))

# from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


# pytestmark = [
#     pytest.mark.integration,
#     pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
# ]

# from datetime import datetime
# from pathlib import Path
# from platformdirs import user_music_path


# from avalon.workflows import AvalonWorkflowClient

# @pytest.mark.asyncio
# async def test_chat_search_returns_a_valid_response() -> None:
#     from avalon.workflows.execution_manager import WorkflowExecutionManager

#     agent = {
#         "agent_id": 6,
#         "name": "Dorothea",
#     }

#     wfe = WorkflowExecutionManager()
#     wfe_id = wfe.create_execution(
#         "New 2026-11-04 22:54:26",
#         "news-flash",
#         agent["name"],
#     )

#     wfe.prepare_client(agent, wfe_id, None, bearer_token="eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJhZ2VudF9pZCI6Nn0.")

#     workflow = AvalonWorkflowClient.from_stdin()
#     workflow.model_context = None

#     output_file = (user_music_path() / "Avalon/news" / f'{datetime.now():%Y-%m-%d} Dorothea.mp3')
#     # await workflow.create_audio("Hallo Flo", output_file, "dorothea")
#     await workflow.mcp.content.create_audio("Hallo Flo", output_file, "dorothea")


# if __name__ == "__main__":
#     activate_hitl_tests()
#     pytest.main([__file__, "-v", "-s", "--capture=no"])
