"""HITL tests for multi-server Ollama model selection.

Prerequisites: Avalon runs with a ``qwen`` model configured in ``models.yaml``;
the configured Qwen Ollama server is reachable and contains that model. Run
manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_llm_switch.py -v -s
"""

from types import SimpleNamespace

import pytest

from app.models_config import load_models_config
from app.runtime.ollama import OllamaRuntime
from hitl_client import HITLTestClient
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


@pytest.mark.asyncio
async def test_mcp_content_create_audio_long() -> None:
    pass
    # content = "Hallo Flo! Schön, dass du da bist. Heute ist der 7. November 2026. Ich habe die wichtigsten Ereignisse für dich zusammengefasst – hier ist dein persönlicher Nachrichten-Überblick.\n\n## AI: Warum ein neuer Bericht über die Automatisierung der KI-Entwicklung durch Anthropic Forscher alarmiert\n\nEin neuer Bericht der Forscher von Anthropic zeigt deutlich auf, wie KI-Systeme ihre eigene Entwicklung zunehmend autonom beschleunigen. Die Ergebnisse liefern klare Beweise dafür, dass KI sich selbst verbessern kann, was den Prozess der rekursiven Selbstverbesserung massiv vorantreibt. Diese Entwicklung könnte deutlich schneller voranschreiten als bisherige Prognosen vermuten ließen, was die Frage aufwirft, ob aktuelle Sicherheitsmaßnahmen mit diesem Tempo Schritt halten können. Während Anthropic sich auf den Börsengang vorbereitet, verdeutlicht der Bericht, dass die Technologie schneller zur Selbstoptimierung findet als gedacht. Auch andere Anbieter wie OpenAI arbeiten bereits intensiv an KI-Systemen, die die Forschung selbst steuern.\n\n[Quelle](https://www.theverge.com/ai-artificial-intelligence/1029126/anthropic-metr-report-accelerating-ai-development)\n\n## Robotic: Der Heimroboter Mobo wird weltweit eingeführt und zur Vorbestellung freigegeben\n\nDer Roboterhersteller AiMOGA Robotics hat auf dem OMODA & JAECOO International User Summit in China den neuen humanoiden Heimroboter Mobo offiziell vorgestellt. Das Gerät ist ab sofort weltweit zur Vorbestellung verfügbar. Mobo nutzt die technologische Expertise der Automobilindustrie, insbesondere von CHERY und seinen Marken, um präzise Wahrnehmung und intelligente Planung zu ermöglichen. Unterstützt durch das MoAgent-System kann der Roboter komplexe Aufgaben verstehen und ausführen. Damit bringt AiMOGA hochmoderne Robotik in den häuslichen Alltag und verbindet industrielle Erfahrung mit der neuen Generation der häuslichen Begleiter.\n\n[Quelle](https://finance.yahoo.com/technology/ai/articles/home-companion-robot-mobo-debut-054900133.html)\n\n## Wirtschaft Global: Taiwan-Konflikt könnte Weltwirtschaft stärker treffen als COVID-Pandemie\n\nDer niederländische Abgeordnete Jan Paternotte warnt vor den massiven wirtschaftlichen Auswirkungen eines Konflikts in der Taiwan-Straße. Laut Paternotte und einer Studie von Bloomberg Economics könnte eine Eskalation die Weltwirtschaft sogar stärker treffen als die COVID-19-Pandemie, mit geschätzten Verlusten von über 10 Billionen US-Dollar im ersten Jahr. Da Taiwan eine Schlüsselrolle im Welthandel und bei der Produktion hochmoderner Computerchips einnimmt, ist Frieden in der Region für die globale Stabilität essenziell. Weltführer müssen die weitreichenden Folgen für Handel und Sicherheit ernst nehmen.\n\n[Quelle](https://www.taiwannews.com.tw/en/news/6473259)\n\n## Wirtschaft in Deutschland: Deutschland verliert seine Betriebe. Und merkt es kaum\n\nDeutschland verzeichnete in den letzten sechs Monaten rund 12.900 Firmenpleiten. Diese Entwicklung ist nicht nur eine gesunde Marktbereinigung, sondern resultiert vor allem aus hohen Kosten, komplexer Bürokratie und einem Mangel an Aufträgen sowie Fachkräften. Besonders der Mittelstand leidet unter der Belastung durch hohe Steuern und teure Energie. Während die Frühindikatoren eine Entspannung zum Jahresende versprechen, bleibt die Tatsache bestehen, dass jeder geschlossene Betrieb ein Stück regionale Substanz und Zukunft verliert.\n\n[Quelle](https://www.merkur.de/wirtschaft/deutschland-verliert-seine-betriebe-und-merkt-es-kaum-zr-94576899.html)\n\n## Politik Bayern: Ilse Aigner soll Bundespräsidentin werden - die Reaktionen - Politik - SZ.de\n\nDie CSU-Politikerin Ilse Aigner wird voraussichtlich die Nachfolge von Frank-Walter Steinmeier als Bundespräsidentin antreten. Während die Union und die SPD ihre Kandidatur bereits unterstützen, hebt SPD-Parteichef Lars Klingbeil ihre integrative Kraft und volksnahe Art hervor. Im Gegensatz dazu kritisiert die Linke das Vorgehen als zu sehr auf die Koalitionspartner konzentriert. Heidi Reichinnek plädiert stattdessen für eine breitere, überparteiliche Kandidatur, um der zunehmenden Unzufriedenheit mit der aktuellen Parteienlandschaft und der allgemeinen Politik gerecht zu werden.\n\n[Quelle](https://www.sueddeutsche.de/politik/ilse-aigner-bundespraesidentin-gruene-spd-linke-reaktionen-li.3575672)\n\n## Politik in München: Große Traueranzeigen für Aiwanger\n\nDer plötzliche Tod des bayerischen Wirtschaftsministers Hubert Aiwanger hat Politik und Verbände in Bayern tief erschüttert. Der 55-jährige Chef der Freien Wähler wurde leblos in einem Hotel in Berlin-Mitte gefunden, nachdem er aufgrund gesundheitlicher Probleme eine geplante Rede nicht halten konnte. In zahlreichen Traueranzeigen wird Aiwanger als ein Parlamentarier mit Herzblut und als Verfechter der freien Rede geehrt. Sowohl Ministerpräsident Markus Söder als auch der Bayerische Landtag gedenken des verstorbenen Politikers."

    # async with HITLTestClient(agent_key="news") as client:
    #     await client.call_tool(
    #         "content.create-audio",
    #         {
    #             "content": content,
    #             "output_file": "/tmp/avalon/hitl_tests/long_audio.mp3",
    #         },
    #     )


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
