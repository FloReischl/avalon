
import asyncio
import logging
import re
import json
from datetime import datetime
from pathlib import Path
from platformdirs import user_music_path


import httpx

from app.api.schemas import LlmTextRequest
from avalon_workflows import AvalonWorkflowClient
from app.services.models import NewsSearchResult, NewsContentResponse

logger = logging.getLogger(__name__)

TOPICS = [
    {
        "label": "AI",
        "search_query": 'AI Development',
        "get_content_query": "AI Development",
        "word_count": 100,
    },
    {
        "label": "Robotic",
        "search_query": "Robotics Advances",
        "get_content_query": "Robotics Advances",
        "word_count": 100,
    },
    {
        "label": "Wirtschaft Global",
        "search_query": "Global Economy",
        "get_content_query": "Global Economy",
        "word_count": 80,
    },
    {
        "label": "Wirtschaft in Deutschland",
        "search_query": "Wirtschaft Deutschland",
        "get_content_query": "Wirtschaft Deutschland",
        "word_count": 80,
    },
    {
        "label": "Politik Bayern",
        "search_query": "Politik Bayern",
        "get_content_query": "Politik Bayern",
        "word_count": 80,
    },
    {
        "label": "Politik in München",
        "search_query": "Politik München",
        "get_content_query": "Politik München",
        "word_count": 80,
    },
]


async def web_news_search(workflow: AvalonWorkflowClient, query: str) -> list[NewsSearchResult]:
    # return await workflow.web_news_search(query, max_results=5, days=1)
    return await workflow.mcp.web.news_search(query, days=1, max_results=5)


async def web_news_get_content(workflow: AvalonWorkflowClient, url: str, query: str) -> list[NewsContentResponse]:
    return await workflow.mcp.web.news_get_content([url], query)

news_search = web_news_search
news_get_content = web_news_get_content


async def _run(workflow: AvalonWorkflowClient) -> None:
    workflow.model_context = None


    # #########################
    # output_file = (user_music_path() / "Avalon/news" / f'{datetime.now():%Y-%m-%d} News.mp3')
    # # await workflow.create_audio("Hallo Flo", output_file, "luise")
    # await workflow.mcp.content.create_audio("Hallo Flo", output_file, "luise")
    # #########################





    text_articles = []
    spoken_articles = []

    for topic in TOPICS:
        label = topic["label"]
        search_query = topic["search_query"]
        get_content_query = topic["get_content_query"]
        word_count = topic["word_count"]

        print(f"Topic: {label}")
        
        candidates = await news_search(workflow, search_query)

        prompt = """# Schlagzeile zum Thema {label}
\n## Aufgabenbeschreibung
\nWähle aus der unten aufgeführten Artikeln den interessantesten für einen allgemeinen Nachrichtenüberblick aus. Antworte mit der URL sowie dem deutschen Titel des ausgewählten Artikels.
\nAntworte ausschließlich mit einem gültigen JSON-Objekt, im Format `{"title": "titel_des_artikels_auf_deutsch", "url": "die_exakte_url_des_artikels"}`.
\n## Artikel
\n<articles>\n"""

        for candidate in candidates:
            part = f"<article>\n<title>{candidate.title}</title>\n<url>{candidate.url}</url>\n<content><![CDATA[{candidate.teaser}]]</content>\n</article>\n"
            prompt += part
        prompt += "</articles>"

        for counter in range(5):
            try:
                raw_response = await workflow.llm(prompt, context=None)
                raw_response = await workflow.api.llm.generate_text(LlmTextRequest())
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

    text_news = await workflow.llm(f"Es ist '{datetime.now().isoformat()}'. Erstelle eine freundliche, vorleseoptimierte Begrüßung inklusive Datum zum persönlichen Nachrichten-Überblick. Die Nachrichten werden unter deiner Begrüßung angefügt.")
    spoken_news = text_news
    text_news += "\n\n" + "\n\n".join(text_articles)
    spoken_news += "\n\n" + "\n\n".join(spoken_articles)

    # create output
    print("creating output")

    output_file = (user_music_path() / "Avalon/news" / f'{datetime.now():%Y-%m-%d} News.mp3')
    await workflow.create_audio(spoken_news, output_file, "annett")

    await workflow.add_agent_message(text_news)


async def main() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        await _run(workflow)


if __name__ == "__main__":
    from avalon_workflows.execution_manager import WorkflowExecutionManager

    agent = {
        "agent_id": 6,
        "name": "Dorothea",
    }

    async def mock_news_search(workflow: AvalonWorkflowClient, search_query: str) -> list[NewsSearchResult] :
        return [
            NewsSearchResult(
                title="Best Technology Keynote Speakers 2027 #1 AI Scott Steinberg",
                url="https://www.futuristsspeakers.com/best-technology-keynote-speakers-2027-ai",
                teaser="### AI Beyond Text\n\nArtificial intelligence is expanding into numerical reasoning, advanced voice interaction, spatial understanding, and simulations of physical environments.\n\nThis creates opportunities beyond traditional chat-based applications.\n\nSpeakers who understand these developments can help audiences recognize how AI may influence forecasting, customer interaction, scientific research, robotics, and industrial operations.\n\n### Physical AI and Intelligent Machines [...] Technical depth should match the audience’s expectations.\n\n### Choosing a Generic AI Presentation\n\nArtificial intelligence is an important subject, but audiences have heard many introductory presentations.\n\nFor 2027, organizers should look for speakers who can explore more specific developments, such as autonomous agents, AI governance, intelligent automation, AI economics, and human-machine collaboration.\n\n### Ignoring Industry Relevance [...] AI keynote speakers focus on the development, adoption, and implications of artificial intelligence.\n\nThey may specialize in machine learning, generative AI, autonomous agents, AI strategy, intelligent automation, or human-AI collaboration.\n\nThese speakers are particularly valuable for organizations introducing AI initiatives or looking to understand how intelligent systems could transform their industries.",
                published_date="2026-11-05 12:34",
                score=0.5
            ),
            NewsSearchResult(
                title="Qatar positioned to shape future of Arab media as AI advances towards superintelligence: Expert - Read Qatar Tribune on the go for unrivalled news coverage",
                url="https://www.qatar-tribune.com/article/261849/nation/qatar-positioned-to-shape-future-of-arab-media-as-ai-advances-towards-superintelligence-expert",
                teaser="One of the most significant developments under discussion is the possibility of artificial superintelligence, a prospective stage in which intelligent systems could exceed human capabilities across a wide range of intellectual activities. [...] Dr Al-Hour stressed that artificial superintelligence remained a hypothetical development rather than an established technological capability. Nevertheless, he believes that preparing for its possible emergence should already form part of long-term strategic planning.\n\nIf such a transition takes place, the difference between human and machine capabilities could widen considerably in particular fields, with consequences extending well beyond the media sector. [...] + A\n\nA -\n\nQatar tribune\n\nKhaled Al Hameidi\n\nDoha\n\nQatar has an opportunity to play a significant role in shaping the future of Arab media as artificial intelligence (AI) advances towards increasingly sophisticated forms of intelligence, potentially transforming how information is produced, analysed and delivered to audiences worldwide, according to academic and economic researcher in Qatar Dr Abdulrahim Al-Hour.",
                published_date="2026-11-05 12:34",
                score=0.5
            ),
            NewsSearchResult(
                title="Betting on AI and robotics, Dyson opens Glilot flagship store in Israel | The Jerusalem Post",
                url="https://www.jpost.com/business-and-innovation/article-913442",
                teaser="By ANNA AHRONHEIM\n\nDyson has opened a new flagship store at BIG FASHION Glilot, north of Tel Aviv, showcasing its latest developments in artificial intelligence (AI), robotics, and personal care technology as the British company looks to push household appliances beyond traditional mechanical engineering. [...] One of the central challenges in the company’s robotics development is enabling machines to navigate intelligently while cleaning effectively.\n\nThe Spot+Scrub AI, one of the products demonstrated at the Glilot opening, combines wet and dry cleaning with AI-powered vision systems designed to identify dirt, debris, and stains. [...] Guy Turner, a design engineer on Dyson’s robotics team in Singapore, spoke with The Jerusalem Post about the engineering behind the company’s latest developments, describing a shift toward smart machines that can understand their surroundings and respond without requiring constant human intervention.\n\n“We believe solving problems in the home is about sensing and perceiving what you want to clean, and creating products for problems that already exist,” Turner said.",
                published_date="2026-11-05 12:34",
                score=0.5
            ),
            NewsSearchResult(
                title="Self-improving AI the key step towards AGI but safety is key: Z.ai founder | South China Morning Post",
                url="https://www.scmp.com/tech/tech-trends/article/3372834/self-improving-ai-key-step-towards-agi-safety-key-zai-founder",
                teaser="Using artificial intelligence to build even smarter systems will make artificial general intelligence (AGI) more achievable, though it would need to be done safely, leading Chinese computer scientist Tang Jie said at an event in Shanghai on Saturday.\n\nThe remarks underscore how AI companies in the US and China are both chasing the holy grail of recursive self-improvement (RSI), where increasingly powerful AI systems also become better at improving themselves in an ever-accelerating “loop”. [...] Advertisement\n\nArtificial intelligence\n\nTechTech Trends\n\n# Self-improving AI the key step towards AGI but safety is key: Z.ai founder\n\nTang says RSI represents a ‘new paradigm’ of R&D that will accelerate AI development even more than it has been\n\n2-MIN READ2-MIN\n\nZ.ai co-founder Tang Jie says RSI is the main research problem for achieving AGI. Photo: CFOTO/Future Publishing via Getty Images\n\nVincent Chowin Shanghai [...] “[Recursive self-improvement] is the main research problem for [achieving] AGI,” said Tang, who is a computer science professor at Tsinghua University and co-founder of Beijing-based artificial intelligence model company Z.ai, developer of the GLM family of models.\n\nSelect Voice\n\nSelect Speed\n\nAI-generated voice",
                published_date="2026-11-05 12:34",
                score=0.5
            ),
            NewsSearchResult(
                title="Uttar Pradesh to launch state Quantum Mission, steps up push for AI and robotics - The Economic Times",
                url="https://m.economictimes.com/news/india/uttar-pradesh-to-launch-state-quantum-mission-steps-up-push-for-ai-and-robotics/articleshow/135421408.cms",
                teaser="Uttar Pradesh is preparing to launch a state-level Quantum Mission as it steps up efforts to develop its artificial intelligence (AI), robotics and advanced technology ecosystem, Alok Kumar, principal secretary, IT and Electronics, said at the ETGovernment AI Vision Conclave in Lucknow on Friday. [...] Arun said the pace of AI development was outstripping that of the internet and that the government was working to address challenges faced by innovators. It was also seeking to reduce the time taken to resolve their problems from weeks or months to days, he said. [...] Ghosh stressed the need to track emerging technology trends, including changes in funding, risks and opportunities, to understand how AI could evolve and reshape industries. She said her team was monitoring these developments to identify early signals that could help stakeholders prepare for future shifts in the technology landscape.",
                published_date="2026-11-05 12:34",
                score=0.5
            ),
        ]

    async def mock_news_get_content(workflow: AvalonWorkflowClient, url: str, query: str):
        return {
            "url": "https://www.scmp.com/tech/tech-trends/article/3372834/self-improving-ai-key-step-towards-agi-safety-key-zai-founder",
            "content": "Using artificial intelligence to build even smarter systems will make artificial general intelligence (AGI) more achievable, though it would need to be done safely, leading Chinese computer scientist Tang Jie said at an event in Shanghai on Saturday.\nThe remarks underscore how AI companies in the US and China are both chasing the holy grail of recursive self-improvement (RSI), where increasingly powerful AI systems also become better at improving themselves in an ever-accelerating “loop”.\n\n“[Recursive self-improvement] is the main research problem for [achieving] AGI,” said Tang, who is a computer science professor at Tsinghua University and co-founder of Beijing-based artificial intelligence model company Z.ai, developer of the GLM family of models.\nAGI refers to a hypothetical AI system that matches or surpasses human beings in all cognitive tasks.\n\nIn recent months, leading US AI start-ups OpenAI and Anthropic have both said that they are starting to see the early signs of RSI. In September, Claude developer Anthropic released a report showing that AI was leading 26 per cent of internal research and development on AI development in August, up from around 1 per cent in March.\nTang did not disclose how much of Z.ai’s R&D was now being done by AI. However, he said in his keynote speech at the World Laureates Forum that RSI represents a “new paradigm” of R&D that would accelerate AI development even more than it has been.\n\nEarlier this year, Tang was one of the first Chinese AI experts and industry leaders to identify RSI as the next stage for AI development.\n\nLast month, Z.ai said that its latest GLM-5.3 model helped optimise its own “inference” infrastructure – the software needed to serve a model quickly and efficiently – for Chinese chips, which had not previously been done before at the same scale.\n\nIn his speech on Saturday, Tang said that as frontier AI models shifted from being simple chatbots to AI agents tasked with complex scientific and research projects, it was logical to turn to AI systems themselves for help, given that human researchers were facing greater engineering difficulties as well as financial constraints.\n\nRSI was a major theme of this year’s World Laureates Forum, an annual gathering of leading global scientists, with several Chinese industry and academic experts sharing presentations about how AI was accelerating the design and manufacturing of semiconductors, which are themselves used to power AI systems.\nHowever, some experts have warned that RSI could lead to humans losing control over AI as the development process accelerates too quickly for humans to understand or intervene.\n\nAcknowledging such concerns, Tang called for human researchers to be “humble” in the face of RSI, arguing that the responsibility for ensuring AI progresses safely should be “shared”.\n\n“Probably … the world should organise something together so that we can guarantee the safety for not just one country but for all the world,” he said.\n\nTang spun Z.ai, also known as Zhipu AI, out of his Tsinghua University laboratory in 2019, with many of his former and current students going on to become core researchers at his company.\n\nSeveral of his students have become key figures in China’s AI industry in their own right, including Moonshot AI CEO Yang Zhilin."
        }

    ##### !!! ACTIVATE FOR DEBUG MODE !!! #####
    news_search = mock_news_search
    news_get_content = mock_news_get_content
    TOPICS = [TOPICS[0]]

    wfe = WorkflowExecutionManager()
    wfe_id = wfe.create_execution(
        "New 2026-11-04 22:54:26",
        "news-flash",
        agent["name"],
    )

    wfe.run_workflow(
        callback=main,
        agent=agent,
        execution_id=wfe_id,
        payload=None,
    )
