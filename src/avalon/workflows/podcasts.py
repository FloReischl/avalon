import asyncio
import json
from datetime import datetime
from pathlib import Path

import yaml

from avalon.shared.service_models import NewsSearchResult, NewsContentResponse
from avalon.workflows import AvalonWorkflowClient

DEBUG_MODE = False

with Path("~/.avalon/workflows/podcasts.yaml").expanduser().open() as config_file:
    workflow_config = yaml.safe_load(config_file)

def get_topics():
    if DEBUG_MODE:
        return workflow_config["testing"]["topics"]
    else:
        return workflow_config["topics"]

async def news_ai_search(workflow: AvalonWorkflowClient, topic) -> list[NewsSearchResult]:
    if DEBUG_MODE:
        return [NewsSearchResult(**item) for item in workflow_config["testing"]["news_ai_search"]]
    return await workflow.client.mcp.news.ai_search(
                topic["search_query"], days=7, max_results=10, include_domains=topic["include_domains"]
            )

async def news_ai_fetch(workflow: AvalonWorkflowClient, urls: list[str], query: str) -> list[NewsContentResponse]:
    if DEBUG_MODE:
        return [NewsContentResponse(**item) for item in workflow_config["testing"]["news_ai_fetch"]]
    return await workflow.mcp.news.ai_fetch(urls, query)


async def main() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        workflow.model_context = None

        for topic in get_topics():
            candidates = await news_ai_search(workflow, topic)
            if not candidates:
                continue
            prompt = workflow_config["selection_prompt"].format(label=topic["label"]) + "\n"
            for candidate in candidates:
                prompt += (
                    f"<article>\n<title>{candidate.title}</title>\n"
                    f"<url>{candidate.url}</url>\n"
                    f"<content><![CDATA[{candidate.snippet}]]</content>\n</article>\n"
                )
            prompt += "</articles>"
            for counter in range(5):
                try:
                    raw_response = await workflow.llm(
                        prompt, context=None, persona=None, instructions=None,
                        output_json_schema={
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {"title": {"type": "string"}, "url": {"type": "string"}},
                                "required": ["title", "url"],
                            },
                        },
                    )
                    selected = json.loads(raw_response)
                    break
                except Exception:
                    if counter >= 2:
                        raise
            if not selected:
                continue
            details = await news_ai_fetch(workflow, [item["url"] for item in selected], str(topic["get_content_query"]))
            details_by_url = {detail.url: detail for detail in details}
            for item in selected:
                title, url = item["title"], item["url"]
                detail = details_by_url[url]
                prompt = workflow_config["creator_prompt"].format(word_count=topic["word_count"])
                abstract = await workflow.llm(f"{prompt}\n\n# {title}\n\n{detail.content}", context=None)

                now = datetime.now()
                prompt = workflow_config["intro_prompt"].format(
                    datetime=now.isoformat(), label=topic["label"], title=title
                )
                intro = await workflow.llm(prompt)
                spoken = f"{intro}\n\n{abstract}"
                await workflow.add_agent_message(f"{spoken}\n\n[Quelle]({url})")

                clean_title = title.replace("/", "-").replace("\0", "")
                output_file = Path.home() / "Music/Avalon/podcasts" / f"{now:%Y-%m-%d} - {clean_title}.mp3"
                await workflow.mcp.content.create_audio(content=spoken, output_file=str(output_file), voice="carina")


def debug_run():
    from avalon.client import AvalonClient
    from avalon.workflows.execution_manager import WorkflowExecutionManager

    wfe = WorkflowExecutionManager(AvalonClient(agent_key="podcast"))
    wfe.run_workflow(callback=main, chat_title="Boulevard Podcasts", workflow_key="podcasts", payload=None)

# DEBUG_MODE = True
if __name__ == "__main__":
    debug_run()
    # if DEBUG_MODE:
    #     debug_run()
    # else:
    #     asyncio.run(main())
