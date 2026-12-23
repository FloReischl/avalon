
import asyncio
import logging
import json
from datetime import datetime
from pathlib import Path
from platformdirs import user_music_path
from dataclasses import dataclass

import httpx
import yaml

from avalon.workflows import AvalonWorkflowClient
from avalon.client import AvalonClient
from avalon.shared.service_models import WebContentResponse, WebSearchResult

logger = logging.getLogger(__name__)

with Path("~/.avalon/workflows/daily-news.yaml").expanduser().open() as config_file:
    workflow_config = yaml.safe_load(config_file)

@dataclass(frozen=True)
class Topic:
    label: str
    searches: list[dict]
    word_count: int

TOPICS = [Topic(**topic) for topic in workflow_config["topics"]]


async def web_news_search(workflow: AvalonWorkflowClient, searches: list[dict]) -> list[dict]:
    results: list[dict] = []
    seen = set()
    for search in searches:
        if search["type"] == "serp":
            hits = await workflow.mcp.web.serp_search(
                search["query"], mode="news", timelimit="d",
                max_results=search["max_results"], region=search["region"] or "us-en",
            )
            for hit in (x for x in hits if x.url not in seen):
                seen.add(hit.url)

                detail = await web_news_fetch(workflow, hit.url)
                if not detail: continue
                item = { "type": "serp", "url": hit.url, "content": detail.content, "summary": detail.content, "title": hit.title }
                if len(item["summary"]) > 1000:
                    item["summary"] = await workflow.llm(f"Fasse folgenden Artikel auf max 200 Wörter zusammen:\n\n---\n\n{item["summary"]}", context=None)

                results.append(item)
        elif search["type"] == "ai":
            hits = await workflow.mcp.news.ai_search(query=search["query"], days=int(search["days"]), max_results=int(search["max_results"]))
            for hit in (x for x in hits if x.url not in seen):
                seen.add(hit.url)
                item = { "type": "ai", "url": hit.url, "summary": hit.snippet, "title": hit.title}
                results.append(item)
    return results


async def web_news_fetch(workflow: AvalonWorkflowClient, url: str) -> WebContentResponse | None:
    try:
        return await workflow.mcp.web.httpx_fetch(url)
    except Exception:
        logger.exception("Failed to fetch article: %s", url)
        return None

# news_search = web_news_search
# news_get_content = web_news_get_content


async def main() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        await _run(workflow)


async def _run(workflow: AvalonWorkflowClient) -> None:
    workflow.model_context = None

    text_articles = []
    spoken_articles = []

    for topic in TOPICS:
        label = topic.label
        word_count = topic.word_count

        print(f"Topic: {label}")
        
        candidates = await web_news_search(workflow, topic.searches)

        if not candidates:
            continue

        prompt = f"""# Schlagzeile zum Thema {label}
\n## Aufgabenbeschreibung
\nWähle aus der unten aufgeführten Artikeln den interessantesten für einen allgemeinen Nachrichtenüberblick aus. Antworte mit der URL sowie dem deutschen Titel des ausgewählten Artikels.
\n## Artikel
\n<articles>\n"""

        for candidate in candidates:
            part = f"<article>\n<title>{candidate["title"]}</title>\n<url>{candidate["url"]}</url>\n<content><![CDATA[{candidate["summary"]}]]</content>\n</article>\n"
            prompt += part
        prompt += "</articles>"

        for counter in range(5):
            try:
                raw_response = await workflow.llm(
                    prompt, context=None,
                    output_json_schema={
                        "type": "object",
                        "properties": {"title": {"type": "string"}, "url": {"type": "string"}},
                        "required": ["title", "url"],
                    },
                )
                selected_article = json.loads(raw_response)
                break
            except Exception as exc:
                if counter >= 2:
                    raise

        (title, url) = (selected_article["title"], selected_article["url"]) # type: ignore
        detail = next(x for x in candidates if x["url"] == url) # await web_news_fetch(workflow, url)
        if detail is None:
            continue
        if detail["type"] == "ai":
            detail["content"] = (await workflow.mcp.news.ai_fetch([detail["url"]], ""))[0].content
        detail_content = f"# {title}\n\n{detail["content"]}"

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
    await workflow.mcp.content.create_audio(
        content=spoken_news, 
        output_file=str(output_file), 
        voice= (await workflow.get_agent()).voice # type: ignore
        )


def activate_debug_mode():
    # global TOPICS, news_search, news_get_content

    from avalon.workflows.execution_manager import WorkflowExecutionManager

    # async def mock_news_search(workflow: AvalonWorkflowClient, search_query: str) -> list[NewsSearchResult]:
    #     return [NewsSearchResult(**item) for item in workflow_config["testing"]["mock_news_search"]]

    # async def mock_news_get_content(workflow: AvalonWorkflowClient, url: str, query: str) -> NewsContentResponse:
    #     return NewsContentResponse(**workflow_config["testing"]["mock_news_get_content"])

    # news_search = mock_news_search
    # news_get_content = mock_news_get_content
    # TOPICS = [TOPICS[0]]

    wfe = WorkflowExecutionManager(AvalonClient(agent_key="news"))
    wfe.run_workflow(
        callback=main,
        chat_title="Daily News",
        workflow_key="daily-news",
        payload=None,
    )


if __name__ == "__main__":
    ## !!! ACTIVATE FOR DEBUGGING !!!
    activate_debug_mode()
    # asyncio.run(main())
