
import asyncio
import re
import json
from datetime import datetime
from pathlib import Path
from platformdirs import user_music_path


import httpx

from avalon_workflows import AvalonWorkflowClient


TOPICS = [
    {
        "label": "AI",
        "search_query": '"artificial intelligence" OR "AI" (breakthrough OR release OR model OR benchmark OR research)',
    },
    {
        "label": "Robotic",
        "search_query": 'robotics OR "humanoid robots" (advancement OR breakthrough OR commercialization OR automation)',
    },
    {
        "label": "Wirtschaft Global",
        "search_query": 'global economy OR "world market" (inflation OR interest rates OR central banks OR trade)',
    },
    {
        "label": "Wirtschaft in Deutschland",
        "search_query": "Wirtschaft Deutschland (Konjunktur OR BIP OR Industrie OR Unternehmen OR Arbeitsmarkt)",
    },
    {
        "label": "Politik Bayern",
        "search_query": "Politik Bayern (Landtag OR Staatsregierung OR Beschluss OR Gesetzesentwurf)",
    },
    {
        "label": "Politik in München",
        "search_query": "Politik München (Stadtrat OR Rathaussitzung OR Anträge OR Kommunalpolitik)",
    },
]


async def tavily_news_search(workflow: AvalonWorkflowClient, search_query: str) -> list[dict]:
    return await workflow.call_tool(
            "web.news_search",
            {
                "topic": search_query,
                "days": 1,
                "max_results": 5,
            },
        )

news_search = tavily_news_search

async def main() -> None:
    workflow = AvalonWorkflowClient.from_stdin()
    workflow.model_context = None

    text_articles = []
    spoken_articles = []

    for topic in TOPICS:
        candidates = await news_search(workflow, topic["search_query"])
        # candidates = await workflow.call_tool(
        #     "web.news_search",
        #     {
        #         "topic": topic["search_query"],
        #         "days": 1,
        #         "max_results": 5,
        #     },
        # )

        # response = await workflow.llm(
        #     (
        #         "Wähle anhand der Teaser den interessantesten Nachrichtenartikel "
        #         "für einen allgemeinen Nachrichtenüberblick aus. "
        #         "Fasse ihn auf Deutsch in 60-80 Wörtern zusammen. "
        #         "Schreibe vorleseoptimiert, sachlich und ohne Regieanweisungen. "
        #         "Verwende ausschließlich Informationen aus den Kandidaten. "
        #         "Antworte ausschließlich mit einem gültigen JSON-Objekt "
        #         'im Format {"url": "candidate_url", "content": "Zusammenfassung"}. '
        #         "Die URL muss exakt aus einem der Kandidaten stammen.\n\n"
        #         f"Candidates:\n{json.dumps(candidates, ensure_ascii=False)}"
        #     ),
        #     context=None,
        # )
        prompt = """# Schlagzeile zum Thema {topic["label"]}

## Aufgabenbeschreibung

- Wähle aus der unten aufgeführten Artikeln den interessantesten für einen allgemeinen Nachrichtenüberblick aus.
- Fasse ihn auf Deutsch in 60-80 Wörtern zusammen.
- Schreibe vorleseoptimiert, sachlich und ohne Regieanweisungen.
- Verwende ausschließlich Informationen aus den Kandidaten.

Antworte ausschließlich mit einem gültigen JSON-Objekt, im Format `{"title": "den_titel_des_artikels", "url": "die_exakte_url_des_artikels", "content": "Deine Zusammenfassung"}`.
Die URL muss die des zusammengefassten Artikels sein.

## Artikel

<articles>\n"""

        for candidate in candidates:
            # part = f"\n\n### {candidate["title"]}\n\nURL: {candidate["url"]}\n\n**Content:**\n{candidate["teaser"]}"
            part = f"<article>\n<title>{candidate["title"]}</title>\n<url>{candidate["url"]}</url>\n<content><![CDATA[{candidate["teaser"]}]]</content>\n</article>\n"
            prompt += part
        prompt += "</articles>"

        raw_response = await workflow.llm(prompt, context=None)
        json_response = re.search(r"\{.*\}", raw_response, re.DOTALL).group(0)
        
        article = json.loads(json_response)

        text_articles.append(
            f'## {topic["label"]}: {article["title"]}\n\n'
            f'{article["content"]}\n\n'
            f'[Quelle]({article["url"]})'
        )

        spoken_articles.append(f'{topic["label"]}: {article["title"]}.\n{article["content"]}')

    text_news = await workflow.llm(f"Es ist '{datetime.now().isoformat()}'. Erstelle eine freundliche, vorleseoptimierte Begrüßung inklusive Datum zum persönlichen Nachrichten-Überblick. Die Nachrichten werden unter deiner Begrüßung angefügt.")
    spoken_news = text_news
    text_news += "\n\n" + "\n\n".join(text_articles)
    spoken_news += "\n\n" + "\n\n".join(spoken_articles)

    # create audio
    output_file = (user_music_path() / "Avalon/news" / f'{datetime.now():%Y-%m-%d} News.mp3')
    await workflow.create_audio(spoken_news, output_file)

    # create text post
    await workflow.add_agent_message(text_news)


if __name__ == "__main__":
    from avalon_workflows.execution_manager import WorkflowExecutionManager

    agent = {
        "agent_id": 6,
        "name": "Dorothea",
    }

    async def mock_news_search(workflow: AvalonWorkflowClient, search_query: str):        
        return [
            {
                "title": "Best Technology Keynote Speakers 2027 #1 AI Scott Steinberg",
                "url": "https://www.futuristsspeakers.com/best-technology-keynote-speakers-2027-ai",
                "teaser": "### AI Beyond Text\n\nArtificial intelligence is expanding into numerical reasoning, advanced voice interaction, spatial understanding, and simulations of physical environments.\n\nThis creates opportunities beyond traditional chat-based applications.\n\nSpeakers who understand these developments can help audiences recognize how AI may influence forecasting, customer interaction, scientific research, robotics, and industrial operations.\n\n### Physical AI and Intelligent Machines [...] Technical depth should match the audience’s expectations.\n\n### Choosing a Generic AI Presentation\n\nArtificial intelligence is an important subject, but audiences have heard many introductory presentations.\n\nFor 2027, organizers should look for speakers who can explore more specific developments, such as autonomous agents, AI governance, intelligent automation, AI economics, and human-machine collaboration.\n\n### Ignoring Industry Relevance [...] AI keynote speakers focus on the development, adoption, and implications of artificial intelligence.\n\nThey may specialize in machine learning, generative AI, autonomous agents, AI strategy, intelligent automation, or human-AI collaboration.\n\nThese speakers are particularly valuable for organizations introducing AI initiatives or looking to understand how intelligent systems could transform their industries."
            },
            {
                "title": "Qatar positioned to shape future of Arab media as AI advances towards superintelligence: Expert - Read Qatar Tribune on the go for unrivalled news coverage",
                "url": "https://www.qatar-tribune.com/article/261849/nation/qatar-positioned-to-shape-future-of-arab-media-as-ai-advances-towards-superintelligence-expert",
                "teaser": "One of the most significant developments under discussion is the possibility of artificial superintelligence, a prospective stage in which intelligent systems could exceed human capabilities across a wide range of intellectual activities. [...] Dr Al-Hour stressed that artificial superintelligence remained a hypothetical development rather than an established technological capability. Nevertheless, he believes that preparing for its possible emergence should already form part of long-term strategic planning.\n\nIf such a transition takes place, the difference between human and machine capabilities could widen considerably in particular fields, with consequences extending well beyond the media sector. [...] + A\n\nA -\n\nQatar tribune\n\nKhaled Al Hameidi\n\nDoha\n\nQatar has an opportunity to play a significant role in shaping the future of Arab media as artificial intelligence (AI) advances towards increasingly sophisticated forms of intelligence, potentially transforming how information is produced, analysed and delivered to audiences worldwide, according to academic and economic researcher in Qatar Dr Abdulrahim Al-Hour."
            },
            {
                "title": "Betting on AI and robotics, Dyson opens Glilot flagship store in Israel | The Jerusalem Post",
                "url": "https://www.jpost.com/business-and-innovation/article-913442",
                "teaser": "ByANNA AHRONHEIM\n\nDyson has opened a new flagship store at BIG FASHION Glilot, north of Tel Aviv, showcasing its latest developments in artificial intelligence (AI), robotics, and personal care technology as the British company looks to push household appliances beyond traditional mechanical engineering. [...] One of the central challenges in the company’s robotics development is enabling machines to navigate intelligently while cleaning effectively.\n\nThe Spot+Scrub AI, one of the products demonstrated at the Glilot opening, combines wet and dry cleaning with AI-powered vision systems designed to identify dirt, debris, and stains. [...] Guy Turner, a design engineer on Dyson’s robotics team in Singapore, spoke with The Jerusalem Post about the engineering behind the company’s latest developments, describing a shift toward smart machines that can understand their surroundings and respond without requiring constant human intervention.\n\n“We believe solving problems in the home is about sensing and perceiving what you want to clean, and creating products for problems that already exist,” Turner said."
            },
            {
                "title": "Self-improving AI the key step towards AGI but safety is key: Z.ai founder | South China Morning Post",
                "url": "https://www.scmp.com/tech/tech-trends/article/3372834/self-improving-ai-key-step-towards-agi-safety-key-zai-founder",
                "teaser": "Using artificial intelligence to build even smarter systems will make artificial general intelligence (AGI) more achievable, though it would need to be done safely, leading Chinese computer scientist Tang Jie said at an event in Shanghai on Saturday.\n\nThe remarks underscore how AI companies in the US and China are both chasing the holy grail of recursive self-improvement (RSI), where increasingly powerful AI systems also become better at improving themselves in an ever-accelerating “loop”. [...] Advertisement\n\nArtificial intelligence\n\nTechTech Trends\n\n# Self-improving AI the key step towards AGI but safety is key: Z.ai founder\n\nTang says RSI represents a ‘new paradigm’ of R&D that will accelerate AI development even more than it has been\n\n2-MIN READ2-MIN\n\nZ.ai co-founder Tang Jie says RSI is the main research problem for achieving AGI. Photo: CFOTO/Future Publishing via Getty Images\n\nVincent Chowin Shanghai [...] “[Recursive self-improvement] is the main research problem for [achieving] AGI,” said Tang, who is a computer science professor at Tsinghua University and co-founder of Beijing-based artificial intelligence model company Z.ai, developer of the GLM family of models.\n\nSelect Voice\n\nSelect Speed\n\nAI-generated voice"
            },
            {
                "title": "Uttar Pradesh to launch state Quantum Mission, steps up push for AI and robotics - The Economic Times",
                "url": "https://m.economictimes.com/news/india/uttar-pradesh-to-launch-state-quantum-mission-steps-up-push-for-ai-and-robotics/articleshow/135421408.cms",
                "teaser": "Uttar Pradesh is preparing to launch a state-level Quantum Mission as it steps up efforts to develop its artificial intelligence (AI), robotics and advanced technology ecosystem, Alok Kumar, principal secretary, IT and Electronics, said at the ETGovernment AI Vision Conclave in Lucknow on Friday. [...] Arun said the pace of AI development was outstripping that of the internet and that the government was working to address challenges faced by innovators. It was also seeking to reduce the time taken to resolve their problems from weeks or months to days, he said. [...] Ghosh stressed the need to track emerging technology trends, including changes in funding, risks and opportunities, to understand how AI could evolve and reshape industries. She said her team was monitoring these developments to identify early signals that could help stakeholders prepare for future shifts in the technology landscape."
            },
        ]

    news_search = mock_news_search
    TOPICS = [TOPICS[0]]

    wfe = WorkflowExecutionManager()
    wfe_id = wfe.create_execution(
        "New 2026-11-04 22:54:26",
        "news-flash",
        agent["name"],
        # None, #wfe.invocation_id,
    )

    wfe.run_workflow(
        callback=main,
        agent=agent,
        execution_id=wfe_id,
        payload=None,
    )
