"""HITL tests for the live Tavily news integration.

Prerequisites: A valid Tavily API key exists in
~/.avalon/security/secrets.json and the Tavily API is reachable.

Run manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_tavily_news_integration.py -v -s
"""

import pytest
from tavily import TavilyClient

from avalon.backend.secrets_config import load_secrets_config
from avalon.backend.services.tavily_news import TavilyNewsService
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


def _service() -> TavilyNewsService:
    secrets = load_secrets_config()
    return TavilyNewsService(TavilyClient(api_key=secrets.tavily.api_key))


def test_tavily_news_search_happy_path() -> None:
    results = _service().news_search("artificial intelligence")

    print(results)
    assert all(
        isinstance(result.title, str)
        and isinstance(result.url, str)
        and isinstance(result.snippet, str)
        and isinstance(result.published_date, str)
        for result in results
    )


def test_tavily_news_get_content_happy_path() -> None:
    results = _service().news_get_content(
        ["https://www.tagesschau.de/"], "current news"
    )

    print(results)
    assert results[0].url == "https://www.tagesschau.de/"
    assert results[0].content


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
