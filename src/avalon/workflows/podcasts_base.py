import json
from datetime import datetime
from pathlib import Path

from avalon.shared.service_models import AiWebSearchResult, AiWebContentResponse
from avalon.workflows import AvalonWorkflowClient


def get_topics(workflow_config: dict, debug_mode: bool):
    if debug_mode:
        return workflow_config["testing"]["topics"]
    else:
        return workflow_config["topics"]

async def news_ai_search(workflow: AvalonWorkflowClient, topic, workflow_config: dict, debug_mode: bool) -> list[AiWebSearchResult]:
    if debug_mode:
        return [AiWebSearchResult(**item) for item in workflow_config["testing"]["news_ai_search"]]
    return await workflow.client.mcp.tavily.search(
        query=topic["search_query"], 
        topic="news",
        time_range="week",
        max_results=int(topic["max_search_results"]), 
        include_domains=topic["include_domains"], 
        exclude_domains=topic["exclude_domains"]
    )

async def news_ai_fetch(workflow: AvalonWorkflowClient, urls: list[str], query: str, workflow_config: dict, debug_mode: bool) -> list[AiWebContentResponse]:
    if debug_mode:
        return [AiWebContentResponse(**item) for item in workflow_config["testing"]["news_ai_fetch"]]
    return await workflow.mcp.tavily.extract(urls, query)


async def start_creation(workflow_config: dict, *, debug_mode: bool = False) -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        workflow.model_context = None

        for topic in get_topics(workflow_config, debug_mode):
            candidates = await news_ai_search(workflow, topic, workflow_config, debug_mode)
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
            details = await news_ai_fetch(workflow, [item["url"] for item in selected], str(topic["get_content_query"]), workflow_config, debug_mode)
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
                voice = (await workflow.get_agent()).voice
                await workflow.mcp.content.create_audio(content=spoken, output_file=str(output_file), voice=voice)

