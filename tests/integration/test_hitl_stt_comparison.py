"""Compare local CPU STT services with a fixed reference recording.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 .venv/bin/python -m pytest \
        tests/integration/test_hitl_stt_comparison.py -v -s
"""

from pathlib import Path
from time import perf_counter
import unicodedata

import pytest

from avalon.backend.stt.parakeet import NvidiaParakeetSttService
from avalon.backend.stt.whisper import FasterWhisperSttService
from hitl_tests import HITL_SKIP_REASON, is_hitl_tests_active


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]

VOICE_PATH = Path(__file__).resolve().parents[2] / 'deploy/faster_qwen3_tts/voices/josie.wav'


def word_error_rate(reference: str, transcript: str) -> float:
    def words(text: str) -> list[str]:
        return ''.join(
            char for char in text.lower() if not unicodedata.category(char).startswith('P')
        ).split()

    expected = words(reference)
    actual = words(transcript)
    previous = list(range(len(actual) + 1))
    for i, expected_word in enumerate(expected, 1):
        current = [i]
        for j, actual_word in enumerate(actual, 1):
            current.append(min(
                current[j - 1] + 1,
                previous[j] + 1,
                previous[j - 1] + (expected_word != actual_word),
            ))
        previous = current
    return previous[-1] / len(expected)


@pytest.mark.asyncio
async def test_compare_local_stt_services() -> None:
    reference = VOICE_PATH.with_suffix('.txt').read_text(encoding='utf-8').strip()
    print(f'\nReferenz: {reference}')
    results = []
    for name, service in (
        ('faster-whisper', FasterWhisperSttService()),
        ('parakeet', NvidiaParakeetSttService()),
    ):
        try:
            start = perf_counter()
            await service.warm_up()
            warmup_seconds = perf_counter() - start
            start = perf_counter()
            transcript = await service.transcribe(VOICE_PATH)
            transcription_seconds = perf_counter() - start
            wer = word_error_rate(reference, transcript)
            print(f'{name}:\n  Transkript: {transcript}\n'
                  f'  Warm-up: {warmup_seconds:.3f} s\n'
                  f'  Transkription: {transcription_seconds:.3f} s\n'
                  f'  WER: {wer:.1%}')
            results.append((name, wer))
        finally:
            await service.unload()

    assert all(wer <= .5 for _, wer in results), f'WER über 50 %: {results}'
