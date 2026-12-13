"""Container HTTP contract without loading the GPU model."""

import importlib.util
from pathlib import Path
import struct
from types import ModuleType

import pytest
from fastapi.testclient import TestClient


def test_container_loads_all_voices_and_synthesizes_wav(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = []

    class Model:
        model = None

        def __init__(self) -> None:
            self.model = self

        def create_voice_clone_prompt(self, ref_audio: str, ref_text: str) -> str:
            calls.append((ref_audio, ref_text))
            return ref_audio

        def generate_voice_clone_streaming(self, **kwargs: object):
            assert kwargs["language"] == "German"
            assert str(kwargs["voice_clone_prompt"]).endswith("josie.wav")
            yield b"samples", 24000, {}

    class FasterModel:
        @classmethod
        def from_pretrained(cls, path: str, **kwargs: object) -> Model:
            assert path == str(tmp_path / "snapshots" / "revision")
            assert kwargs["local_files_only"] is True
            return Model()

    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "main").write_text("revision", encoding="utf-8")
    faster = ModuleType("faster_qwen3_tts")
    faster.FasterQwen3TTS = FasterModel
    soundfile = ModuleType("soundfile")
    soundfile.write = lambda stream, audio, sample_rate, format: stream.write(b"RIFF" + audio)
    torch = ModuleType("torch")
    torch.bfloat16 = object()
    monkeypatch.setitem(__import__("sys").modules, "faster_qwen3_tts", faster)
    monkeypatch.setitem(__import__("sys").modules, "soundfile", soundfile)
    monkeypatch.setitem(__import__("sys").modules, "torch", torch)
    path = Path(__file__).resolve().parents[2] / "deploy/faster_qwen3_tts/app.py"
    spec = importlib.util.spec_from_file_location("qwen_container_app", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "MODEL_CACHE", tmp_path)
    voices = tmp_path / "voices"
    voices.mkdir()
    for name in ("josie", "neue_stimme"):
        (voices / f"{name}.wav").write_bytes(b"audio")
        (voices / f"{name}.txt").write_text(f"Text für {name}", encoding="utf-8")
    monkeypatch.setattr(module, "VOICES_DIR", voices)

    with TestClient(module.app) as client:
        assert {Path(path).stem: text for path, text in calls} == {
            "josie": "Text für josie",
            "neue_stimme": "Text für neue_stimme",
        }
        assert client.get("/health").status_code == 200
        response = client.post("/synthesize_streaming", json={"text": "Hallo", "voice": "josie"})
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/octet-stream"
        assert response.content == struct.pack("!I", 11) + b"RIFFsamples" + struct.pack("!I", 0)
        assert client.post("/synthesize_streaming", json={"text": "Hallo", "voice": "unknown"}).status_code == 400

        def fail_before(**kwargs):
            raise RuntimeError("initial failure")
            yield

        monkeypatch.setattr(module.app.state.runtime.model, "generate_voice_clone_streaming", fail_before)
        response = client.post("/synthesize_streaming", json={"text": "Hallo", "voice": "josie"})
        assert response.status_code == 500
        assert "initial failure" in response.json()["detail"]

        def fail_after(**kwargs):
            yield b"samples", 24000, {}
            raise RuntimeError("later failure")

        monkeypatch.setattr(module.app.state.runtime.model, "generate_voice_clone_streaming", fail_after)
        response = client.post("/synthesize_streaming", json={"text": "Hallo", "voice": "josie"})
        detail = b"RuntimeError: later failure"
        assert response.status_code == 200
        assert response.content == (struct.pack("!I", 11) + b"RIFFsamples"
                                    + struct.pack("!II", 0xffffffff, len(detail)) + detail)
