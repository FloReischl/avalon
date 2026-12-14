
import asyncio
import logging
import re
import json
from datetime import datetime
from pathlib import Path
from platformdirs import user_music_path
from dataclasses import dataclass

import httpx
import yaml

from avalon.workflows import AvalonWorkflowClient
from avalon.client import AvalonClient
from avalon.shared.service_models import NewsContentResponse, NewsSearchResult

logger = logging.getLogger(__name__)

with Path("~/.avalon/workflows/daily-news.yaml").expanduser().open() as config_file:
    workflow_config = yaml.safe_load(config_file)

@dataclass(frozen=True)
class Topic:
    label: str
    search_query: str
    get_content_query: str
    word_count: int

TOPICS = [Topic(**topic) for topic in workflow_config["topics"]]


async def web_news_search(workflow: AvalonWorkflowClient, query: str) -> list[NewsSearchResult]:
    # return await workflow.web_news_search(query, max_results=5, days=1)
    return await workflow.client.mcp.news.ai_search(query, days=1, max_results=5)


async def web_news_get_content(workflow: AvalonWorkflowClient, url: str, query: str) -> NewsContentResponse:
    # return await workflow.web_news_get_content(url, query)
    return (await workflow.mcp.news.ai_fetch([url], query))[0]

news_search = web_news_search
news_get_content = web_news_get_content


async def main() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        await _run(workflow)


async def _run(workflow: AvalonWorkflowClient) -> None:
    workflow.model_context = None

    text_articles = []
    spoken_articles = []

    for topic in TOPICS:
        label = topic.label
        search_query = topic.search_query
        get_content_query = topic.get_content_query
        word_count = topic.word_count

        print(f"Topic: {label}")
        
        candidates = await news_search(workflow, search_query)

        prompt = """# Schlagzeile zum Thema {label}
\n## Aufgabenbeschreibung
\nWähle aus der unten aufgeführten Artikeln den interessantesten für einen allgemeinen Nachrichtenüberblick aus. Antworte mit der URL sowie dem deutschen Titel des ausgewählten Artikels.
\nAntworte ausschließlich mit einem gültigen JSON-Objekt, im Format `{"title": "titel_des_artikels_auf_deutsch", "url": "die_exakte_url_des_artikels"}`.
\n## Artikel
\n<articles>\n"""

        for candidate in candidates:
            part = f"<article>\n<title>{candidate.title}</title>\n<url>{candidate.url}</url>\n<content><![CDATA[{candidate.snippet}]]</content>\n</article>\n"
            prompt += part
        prompt += "</articles>"

        for counter in range(5):
            try:
                raw_response = await workflow.llm(prompt, context=None)
                json_response = re.search(r"\{.*\}", raw_response, re.DOTALL).group(0)
                selected_article = json.loads(json_response)
                break
            except Exception as exc:
                if counter >= 2:
                    raise

        (title, url) = (selected_article["title"], selected_article["url"])
        detail = await news_get_content(workflow, url, get_content_query)
        detail_content = f"# {title}\n\n{detail.content}"

        prompt = f"Fasse folgenden Artikel auf deutsch in ca. {word_count} Wörtern zusammen. " \
                  "Schreibe vorleseoptimiert, sachlich und ohne Regieanweisungen." \
                 f"\n\n---\n\n{detail_content}"

        abstract = await workflow.llm(prompt, context=None)

        text_articles.append(
            f'## {label}: {title}\n\n'
            f'{abstract}\n\n'
            f'[Quelle]({url})'
        )

        spoken_articles.append(f'{label}: {title}.\n{abstract}')

    text_news = await workflow.llm(f"Es ist '{datetime.now().isoformat()}'. "
                                    "Erstelle eine freundliche, vorleseoptimierte Begrüßung zum persönlichen Nachrichtenüberblick. "
                                    "Erwähne dabei deinen Namen und das aktuelle Datum. "
                                    "Die Nachrichten werden unter deiner Begrüßung angefügt.")
    spoken_news = text_news
    text_news += "\n\n" + "\n\n".join(text_articles)
    spoken_news += "– \n\n" + "\n\n".join(spoken_articles)

    # write text to chat
    await workflow.add_agent_message(text_news)

    # create output
    print("creating output")

    output_file = (user_music_path() / "Avalon/daily-news" / f'{datetime.now():%Y-%m-%d} Daily-News.mp3')
    await workflow.mcp.content.create_audio(content=spoken_news, output_file=str(output_file), voice="gabriele")


def activate_debug_mode():
    global TOPICS, news_search, news_get_content

    from avalon.workflows.execution_manager import WorkflowExecutionManager

    agent = {
        "agent_id": 6,
        "key": "news",
    }

    async def mock_news_search(workflow: AvalonWorkflowClient, search_query: str) -> list[NewsSearchResult]:
        return [NewsSearchResult(**item) for item in workflow_config["testing"]["mock_news_search"]]

    async def mock_news_get_content(workflow: AvalonWorkflowClient, url: str, query: str) -> NewsContentResponse:
        return NewsContentResponse(**workflow_config["testing"]["mock_news_get_content"])

    news_search = mock_news_search
    news_get_content = mock_news_get_content
    TOPICS = [TOPICS[0]]

    wfe = WorkflowExecutionManager()
    wfe_id = wfe.create_execution(
        "Daily News",
        "daily-news",
        "news",
    )

    wfe.run_workflow(
        callback=main,
        agent=agent,
        execution_id=wfe_id,
        payload=None,
    )


if __name__ == "__main__":
    ## !!! ACTIVATE FOR DEBUGGING !!!
    # activate_debug_mode()

    asyncio.run(main())
