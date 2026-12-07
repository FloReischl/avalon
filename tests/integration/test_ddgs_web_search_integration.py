"""Opt-in integration test for the live DDGS-backed web search service.

Run explicitly with::

    AVALON_RUN_DDGS_INTEGRATION=1 ./.venv/bin/python -m pytest \
        tests/integration/test_ddgs_web_search_integration.py -q -s
"""

import os
from unittest.mock import Mock

import pytest

from avalon.backend.services.web_search import WebSearchService

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("AVALON_RUN_DDGS_INTEGRATION") != "1",
        reason="Set AVALON_RUN_DDGS_INTEGRATION=1 to call the live DDGS service.",
    ),
]


@pytest.mark.asyncio
async def test_ddgs_news_search_returns_normalized_results() -> None:
    results = await WebSearchService(history=Mock()).search(
        "artificial intelligence", mode="news", timelimit="d"
    )

    assert results
    assert all(
        isinstance(result.title, str)
        and isinstance(result.url, str)
        and isinstance(result.snippet, str)
        for result in results
    )


if __name__ == "__main__":
    os.environ["AVALON_RUN_DDGS_INTEGRATION"] = "1"
    pytest.main([__file__, "-k", "test_ddgs_news_search_returns_normalized_results", "-v", "-s", "--capture=no" ])
