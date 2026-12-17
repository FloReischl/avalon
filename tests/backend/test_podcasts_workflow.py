import asyncio
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from avalon.shared.service_models import NewsContentResponse, NewsSearchResult


def test_multiple_selected_articles_are_fetched_together_and_processed_separately(monkeypatch):
    monkeypatch.setattr(Path, "open", lambda *args, **kwargs: io.StringIO("{}"))
    path = Path(__file__).resolve().parents[2] / "src/avalon/workflows/podcasts.py"
    spec = importlib.util.spec_from_file_location("podcasts_workflow_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.workflow_config = {
        "topics": [{"label": "News", "get_content_query": "topic", "word_count": 100}],
        "selection_prompt": "Choose {label}",
        "creator_prompt": "Write {word_count}",
        "intro_prompt": "Intro {title}",
    }
    module.news_ai_search = AsyncMock(return_value=[
        NewsSearchResult(title="Candidate", url="https://one", snippet="Text", score=0.9, published_date=None)
    ])
    fetch = AsyncMock(return_value=[
        NewsContentResponse(url="https://two", content="Second content"),
        NewsContentResponse(url="https://one", content="First content"),
    ])
    llm = AsyncMock(side_effect=[
        json.dumps([{"title": "First", "url": "https://one"}, {"title": "Second", "url": "https://two"}]),
        "First podcast", "First intro", "Second podcast", "Second intro",
    ])
    message = AsyncMock()
    audio = AsyncMock()
    workflow = SimpleNamespace(llm=llm, add_agent_message=message, mcp=SimpleNamespace(
        news=SimpleNamespace(ai_fetch=fetch), content=SimpleNamespace(create_audio=audio)
    ))

    class Context:
        async def __aenter__(self):
            return workflow

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(module.AvalonWorkflowClient, "from_stdin", lambda: Context())
    asyncio.run(module.main())

    fetch.assert_awaited_once_with(["https://one", "https://two"], "topic")
    assert llm.await_args_list[0].kwargs["output_json_schema"]["type"] == "array"
    assert "First content" in llm.await_args_list[1].args[0]
    assert "Second content" in llm.await_args_list[3].args[0]
    assert [call.args[0] for call in message.await_args_list] == [
        "First intro\n\nFirst podcast\n\n[Quelle](https://one)",
        "Second intro\n\nSecond podcast\n\n[Quelle](https://two)",
    ]
    assert audio.await_count == 2
    assert "First.mp3" in str(audio.await_args_list[0].kwargs["output_file"])
    assert "Second.mp3" in str(audio.await_args_list[1].kwargs["output_file"])
