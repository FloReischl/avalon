"""Idle lifecycle of the TTS container without loading the model."""

import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


@pytest.fixture
def app_module(monkeypatch):
    import sys

    for name in ("soundfile", "torch", "faster_qwen3_tts"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules["faster_qwen3_tts"].FasterQwen3TTS = object
    path = Path(__file__).resolve().parents[2] / "deploy/faster_qwen3_tts/app.py"
    spec = importlib.util.spec_from_file_location("qwen_idle_app", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_active_synthesis_prevents_idle_shutdown(app_module, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(app_module, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monitor = app_module.IdleMonitor()
    started = asyncio.Event()
    finish = asyncio.Event()

    async def synthesis(scope, receive, send):
        started.set()
        await finish.wait()
        raise RuntimeError("failed synthesis")

    tracked = app_module.TrackSynthesis(synthesis)
    request = asyncio.create_task(tracked({"type": "http", "path": "/synthesize_streaming", "app": SimpleNamespace(state=SimpleNamespace(idle=monitor))}, None, None))
    await started.wait()
    now[0] = 7200
    assert monitor.active == 1
    finish.set()
    with pytest.raises(RuntimeError, match="failed synthesis"):
        await request
    assert monitor.active == 0
    assert monitor.last_finished == 7200


@pytest.mark.asyncio
async def test_idle_watch_stops_only_after_deadline(app_module, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(app_module, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monitor = app_module.IdleMonitor()
    signals = []
    monkeypatch.setattr(app_module.os, "kill", lambda pid, sig: signals.append((pid, sig)))

    async def sleep(_):
        now[0] += 1800
        if now[0] == 1800:
            monitor.active = 1
        elif now[0] == 3600:
            monitor.active = 0
            monitor.last_finished = now[0]

    monkeypatch.setattr(app_module.asyncio, "sleep", sleep)
    await monitor.watch()
    assert now[0] == 7200
    assert len(signals) == 1
