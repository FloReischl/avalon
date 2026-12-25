import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from avalon.shared.service_models import AiWebContentResponse, AiWebSearchResult
from avalon.workflows import podcasts_base as module


def test_multiple_selected_articles_are_fetched_together_and_processed_separately(monkeypatch):
    workflow_config = {
        "topics": [{"label": "News", "get_content_query": "topic", "word_count": 100}],
        "selection_prompt": "Choose {label}",
        "creator_prompt": "Write {word_count}",
        "intro_prompt": "Intro {title}",
    }
    monkeypatch.setattr(module, "news_ai_search", AsyncMock(return_value=[
        AiWebSearchResult(title="Candidate", url="https://one", snippet="Text", score=0.9, published_date=None)
    ]))
    fetch = AsyncMock(return_value=[
        AiWebContentResponse(url="https://two", content="Second content"),
        AiWebContentResponse(url="https://one", content="First content"),
    ])
    llm = AsyncMock(side_effect=[
        json.dumps([{"title": "First", "url": "https://one"}, {"title": "Second", "url": "https://two"}]),
        "First podcast", "First intro", "Second podcast", "Second intro",
    ])
    message = AsyncMock()
    audio = AsyncMock()
    workflow = SimpleNamespace(llm=llm, add_agent_message=message, get_agent=AsyncMock(return_value=SimpleNamespace(voice="josie")), mcp=SimpleNamespace(
        tavily=SimpleNamespace(extract=fetch), content=SimpleNamespace(create_audio=audio)
    ))

    class Context:
        async def __aenter__(self):
            return workflow

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(module.AvalonWorkflowClient, "from_stdin", lambda: Context())
    asyncio.run(module.start_creation(workflow_config))

    fetch.assert_awaited_once_with(["https://one", "https://two"], "topic")
    assert llm.await_args_list[0].kwargs["output_json_schema"]["type"] == "array"
    assert "First content" in llm.await_args_list[1].args[0]
    assert "Second content" in llm.await_args_list[3].args[0]
    assert [call.args[0] for call in message.await_args_list] == [
        "First intro\n\nFirst podcast\n\n[Quelle](https://one)",
        "Second intro\n\nSecond podcast\n\n[Quelle](https://two)",
    ]
    assert audio.await_count == 2
    assert all(call.kwargs["voice"] == "josie" for call in audio.await_args_list)
    assert "First.mp3" in str(audio.await_args_list[0].kwargs["output_file"])
    assert "Second.mp3" in str(audio.await_args_list[1].kwargs["output_file"])


def test_entrypoint_loads_its_config_and_passes_it_to_shared_workflow(monkeypatch, tmp_path):
    from avalon.workflows import podcasts

    config_file = tmp_path / "podcasts.yaml"
    config_file.write_text("topics: []\n", encoding="utf-8")
    real_expanduser = Path.expanduser
    monkeypatch.setattr(Path, "expanduser", lambda path: config_file if str(path) == "~/.avalon/workflows/podcasts.yaml" else real_expanduser(path))
    start = AsyncMock()
    monkeypatch.setattr(podcasts, "start_creation", start)

    asyncio.run(podcasts.main())

    start.assert_awaited_once_with({"topics": []}, debug_mode=False)


def test_news_search_uses_tavily_for_one_week():
    search = AsyncMock(return_value=[])
    workflow = SimpleNamespace(client=SimpleNamespace(mcp=SimpleNamespace(tavily=SimpleNamespace(search=search))))
    topic = {"search_query": "AI", "max_search_results": 5, "include_domains": ["example.com"], "exclude_domains": []}
    assert asyncio.run(module.news_ai_search(workflow, topic, {}, False)) == []
    search.assert_awaited_once_with(query="AI", topic="news", time_range="week", max_results=5, include_domains=["example.com"], exclude_domains=[])
