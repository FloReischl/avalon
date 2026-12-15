import asyncio
import threading
from pathlib import Path

import numpy as np
import pytest

from avalon.backend.stt.parakeet import NvidiaParakeetSttService


@pytest.mark.asyncio
async def test_warm_up_and_transcribe_use_cpu_int8_model() -> None:
    loads, calls = [], []

    class Model:
        def recognize(self, audio, **kwargs):
            calls.append((audio, kwargs))
            return ' Hallo Avalon '

    def factory(*args, **kwargs):
        loads.append((args, kwargs))
        return Model()

    service = NvidiaParakeetSttService(model_factory=factory)
    await service.warm_up()
    assert await service.transcribe(Path('input.wav')) == 'Hallo Avalon'
    assert loads == [(('nemo-parakeet-tdt-0.6b-v3',), {
        'quantization': 'int8', 'providers': ['CPUExecutionProvider'],
    })]
    assert np.array_equal(calls[0][0], np.zeros(16000, dtype=np.float32))
    assert calls[0][1] == {'sample_rate': 16000}
    assert calls[1] == ('input.wav', {'channel': 'mean'})
    await service.unload()


@pytest.mark.asyncio
async def test_cancelled_inference_keeps_model_locked_until_worker_finishes() -> None:
    entered, release, second_entered = threading.Event(), threading.Event(), threading.Event()

    class Model:
        def recognize(self, audio, **kwargs):
            if audio == 'first.wav':
                entered.set()
                release.wait()
            else:
                second_entered.set()
            return 'text'

    service = NvidiaParakeetSttService(model_factory=lambda *args, **kwargs: Model())
    first = asyncio.create_task(service.transcribe(Path('first.wav')))
    assert await asyncio.to_thread(entered.wait, 2)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(service.transcribe(Path('second.wav')))
    await asyncio.sleep(.05)
    assert not second_entered.is_set()
    release.set()
    assert await second == 'text'
    await service.unload()


@pytest.mark.asyncio
async def test_idle_unload_and_call_residency() -> None:
    loads = []

    class Model:
        def recognize(self, audio, **kwargs):
            return 'text'

    def factory(*args, **kwargs):
        loads.append(1)
        return Model()

    service = NvidiaParakeetSttService(idle_unload_seconds=.05, model_factory=factory)
    await service.set_audio_call_active(True)
    await service.warm_up()
    await asyncio.sleep(.1)
    await service.transcribe(Path('first.wav'))
    assert len(loads) == 1
    await service.set_audio_call_active(False)
    await asyncio.sleep(.2)
    await service.transcribe(Path('second.wav'))
    assert len(loads) == 2
    await service.unload()


@pytest.mark.asyncio
async def test_load_failure_propagates_and_can_retry() -> None:
    def factory(*args, **kwargs):
        raise RuntimeError('model unavailable')

    service = NvidiaParakeetSttService(model_factory=factory)
    with pytest.raises(RuntimeError, match='model unavailable'):
        await service.warm_up()
    with pytest.raises(RuntimeError, match='model unavailable'):
        await service.transcribe(Path('input.wav'))
