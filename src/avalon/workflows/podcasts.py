import asyncio
import json
import re
from datetime import datetime
from pathlib import Path

import yaml

from avalon.workflows import AvalonWorkflowClient


async def main() -> None:
    with Path("~/.avalon/workflows/podcasts.yaml").expanduser().open() as config_file:
        config = yaml.safe_load(config_file)

    async with AvalonWorkflowClient.from_stdin() as workflow:
        workflow.model_context = None

        for topic in config["topics"]:
            candidates = await workflow.client.mcp.news.ai_search(
                topic["search_query"], days=1, max_results=5
            )
            prompt = config["selection_prompt"].format(label=topic["label"]) + "\n"
            for candidate in candidates:
                prompt += (
                    f"<article>\n<title>{candidate.title}</title>\n"
                    f"<url>{candidate.url}</url>\n"
                    f"<content><![CDATA[{candidate.snippet}]]</content>\n</article>\n"
                )
            prompt += "</articles>"
            for counter in range(5):
                try:
                    raw_response = await workflow.llm(prompt, context=None, persona=None, instructions=None)
                    json_response = re.search(r"\{.*\}", raw_response, re.DOTALL).group(0)
                    selected = json.loads(json_response)
                    break
                except Exception:
                    if counter >= 2:
                        raise
            title, url = selected["title"], selected["url"] # pyright: ignore[reportPossiblyUnboundVariable]

            detail = (await workflow.mcp.news.ai_fetch([url], topic["get_content_query"]))[0]
            prompt = config["creator_prompt"].format(word_count=topic["word_count"])
            abstract = await workflow.llm(f"{prompt}\n\n# {title}\n\n{detail.content}", context=None)

            now = datetime.now()
            prompt = config["intro_prompt"].format(
                datetime=now.isoformat(), label=topic["label"], title=title
            )
            intro = await workflow.llm(prompt)
            spoken = f"{intro}\n\n{abstract}"
            await workflow.add_agent_message(f"{spoken}\n\n[Quelle]({url})")

            clean_title = title.replace("/", "-").replace("\0", "")
            output_file = Path.home() / "Music/Avalon/podcasts" / f"{now:%Y-%m-%d} - {clean_title}.mp3"
            await workflow.mcp.content.create_audio(
                content=spoken, output_file=str(output_file), voice="josie"
            )


if __name__ == "__main__":
    asyncio.run(main())
