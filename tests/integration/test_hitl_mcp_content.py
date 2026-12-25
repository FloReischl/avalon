"""HITL tests for multi-server Ollama model selection.

Prerequisites: Avalon runs with a ``qwen`` model configured in ``models.yaml``;
the configured Qwen Ollama server is reachable and contains that model. Run
manually with:

    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=backend:tests/integration \\
      ./.venv/bin/python -m pytest tests/integration/test_hitl_llm_switch.py -v -s
"""

from types import SimpleNamespace
from typing import Literal

import pytest

from avalon.backend.models_config import load_models_config
from avalon.backend.runtime.ollama import OllamaRuntime
from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active
from avalon.client import AvalonClient
from avalon.backend.tts.base import _MAPPINGS

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


# @pytest.mark.asyncio
# async def test_create_greetings() -> None:
#     global _MAPPINGS

#     content = "Hallo!"
#     print("")

#     for i in range(10):
#         print(f"turn: {i}")
#         async with AvalonClient(agent_key="news") as client:
#             await client.mcp.content.create_audio(
#                 content, f"/tmp/avalon/annett {i}.mp3", "ember"
#             )

    # for voice, _ in _MAPPINGS.items():
    #     print(f"voice: {voice}")
    #     async with AvalonClient(agent_key="news") as client:
    #         await client.mcp.content.create_audio(
    #             content, f"/tmp/avalon/{voice}.mp3", voice
    #         )


@pytest.mark.asyncio
async def test_mcp_content_create_audio() -> None:
    # content = "Flo lässt ausrichten: Über Audio kommunizieren heißt ja nicht, selbst reden müssen."
    content = "Hallo, kleiner Raphael! Heute ist ein ganz besonderer Tag, und ich möchte dir eine Geschichte erzählen. Setz dich gemütlich hin und hör gut zu.\n\nEs war einmal ein Dorf, das tief in einem weichen, weißen Winterwald lag. Die Tannenbäume trugen schwere Lasten aus Schnee auf ihren Zweigen, und die Luft war so klar und kalt, dass man seinen eigenen Atem als kleine Wolken sehen konnte. In diesem Dorf gab es eine ganz besondere Tradition. Wenn die Sterne besonders hell am Himmel funkelten, hieß es, dass das Christkind unterwegs sei.\n\nDas Christkind war kein gewöhnliches Wesen. Es trug ein Gewand, das aus dem Licht des Mondes gewebt zu sein schien, und seine Haare glänzten wie feiner Silberdraht. Es bewegte sich nicht wie ein Mensch, sondern es schien fast zu schweben. Überall, wo es hinging, blühten winzige, eisblaue Blumen im Schnee auf, die nur für einen Moment existierten, bevor sie wieder zu Glitzer zerfielen.\n\nIn diesem Dorf lebte ein kleiner Junge, der ein bisschen wie du, Raphael, neugierig war. Er saß am Fenster und beobachtete, wie die Flocken tanzten. Er fragte sich: „Woher kommt das Christkind eigentlich? Und was macht es den ganzen Tag?“\n\nIn dieser Nacht geschah etwas Besonderes. Das Christkind erreichte das Dorf. Es blieb nicht vor den Häusern stehen, sondern es suchte die Orte auf, an denen die Menschen am meisten träumten. Es besuchte die Kranken, damit sie eine friedliche Nacht hatten, und es besuchte die Kinder, damit ihre Träume von Abenteuern und Schokolade waren.\n\nDas Christkind hatte einen magischen Beutel bei sich. In diesem Beutel waren keine schweren Geschenke aus Holz oder Metall. Nein, in diesem Beutel sammelte es die „kleinen Wunder“. Es sammelte das Lachen eines Babys, den Duft von frisch gebackenen Plätzchen, das Gefühl von Wärme an einem kalten Tag und die Geborgenheit, wenn man in den Armen von seinen Liebsten liegt.\n\nDas Christkind schwebte über die Dächer und sammelte diese Momente ein, um sie zu bewahren. Es wusste, dass die Menschen oft vergessen, wie wichtig diese kleinen Dinge sind, wenn der Alltag sie einholt. Deshalb verteilte es diese Wunder nachts wieder zurück. Es streute ein bisschen Mut in die Herzen derer, die Angst hatten, und ein bisschen Freude in die Augen derer, die traurig waren.\n\nEines Nachts, als das Christkind direkt vor dem Fenster des Dorfes landete, sah es einen kleinen Jungen, der genau wie Raphael im Schnee spielte. Das Christkind lächelte. Es wusste, dass dieser Junge ein großes Herz hatte. Es nahm eine Handvoll aus seinem Beutel und streute sie über den Schnee. Plötzlich begann der Schnee nicht mehr einfach nur zu fallen. Er begann zu leuchten. Jeder Schneeflocke schien ein winziges Licht zu tragen, das den Weg zu den schönsten Träumen wies.\n\nDas Christkind flüsterte dem Jungen ein Geheimnis zu, das nur ein Kind hören konnte: „Die größten Geschenke sind nicht die, die man auspacken kann, sondern die, die man fühlt. Die Liebe deiner Familie, die Wärme deines Zuhauses und die Freude in deinem eigenen Herzen – das sind die Schätze, die niemals verbraucht werden können.“\n\nDann stieg das Christkind wieder in die Lüfte, höher und höher, bis es zwischen den Sternen verschwand. Zurück blieb nur der leuchtende Schnee und ein Gefühl von tiefer Ruhe im Dorf. Die Menschen wachten auf und spürten eine unglaubliche Wärme in ihren Herzen, obwohl es draußen so kalt war. Sie wussten nun, dass das Christkind da gewesen war.\n\nUnd während du jetzt diese Geschichte hörst, Raphael, denk daran: Auch wenn man das Christkind nicht immer sehen kann, so ist es da. Es ist in jedem Lächeln, in jedem freundlichen Wort und in jedem Moment, in dem du dich geliebt fühlst.\n\nIch wünsche dir, kleiner Raphael, ein wunderschönes, friedliches und magisches Weihnachtsfest. Frohe Weihnachten!"

    timeout_sec = 600
    async with AvalonClient(agent_key="news", timeout=timeout_sec) as client:
        await client.mcp.content.create_audio(
            content, "/tmp/avalon/hitl_tests/Raphael.mp3", voice="bubbie", timeout=timeout_sec
        )


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
