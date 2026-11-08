"""Unit tests for the Audio8 container HTTP service."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient


APP_PATH = Path("deploy/audio8/app.py")
SPEC = importlib.util.spec_from_file_location("audio8_app", APP_PATH)
assert SPEC and SPEC.loader
audio8_app = importlib.util.module_from_spec(SPEC)
sys.modules["audio8_app"] = audio8_app
SPEC.loader.exec_module(audio8_app)


class FakeTensor:
    def __init__(self, value: object) -> None:
        self.value = value
        self.devices: list[str] = []

    def to(self, device: str) -> "FakeTensor":
        self.devices.append(device)
        return self


class FakeWaveform:
    def __getitem__(self, key: object) -> "FakeWaveform":
        return self

    def float(self) -> "FakeWaveform":
        return self

    def cpu(self) -> "FakeWaveform":
        return self

    def numpy(self) -> np.ndarray:
        return np.array([0.1, -0.1], dtype=np.float32)


class NullContext:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *args: object) -> None:
        return None


def test_synthesize_passes_profile_and_spike_sampling_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    processor_calls: list[dict[str, object]] = []
    generate_calls: list[dict[str, object]] = []
    input_tensor = FakeTensor("input")

    def processor(**kwargs: object) -> dict[str, FakeTensor]:
        processor_calls.append(kwargs)
        return {"input_ids": input_tensor}

    class Model:
        config = SimpleNamespace(codec_sample_rate=24_000)

        def generate(self, **kwargs: object) -> object:
            generate_calls.append(kwargs)
            return SimpleNamespace(codes="codes")

        def decode_audio(self, codes: str) -> tuple[object, list[int]]:
            assert codes == "codes"
            return FakeWaveform(), [2]

    monkeypatch.setattr(audio8_app.torch, "inference_mode", lambda: NullContext())
    runtime = audio8_app.Audio8Runtime.__new__(audio8_app.Audio8Runtime)
    runtime.processor = processor
    runtime.model = Model()
    runtime.profiles = {
        "annett": {"reference_codes": "profile-codes", "reference_text": "Profiltext"}
    }

    wav = audio8_app.synthesize_wav(runtime, "Hallo", "annett")

    assert wav.startswith(b"RIFF")
    assert processor_calls == [{
        "text": ["Hallo"],
        "reference_codes": ["profile-codes"],
        "reference_text": ["Profiltext"],
        "return_tensors": "pt",
    }]
    assert input_tensor.devices == ["cuda"]
    assert generate_calls == [{
        "input_ids": input_tensor,
        "max_new_tokens": 1024,
        "temperature": 0.8,
        "top_p": 0.95,
        "top_k": 50,
        "do_sample": True,
        "return_dict_in_generate": True,
    }]


def test_http_contract_and_request_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    @audio8_app.asynccontextmanager
    async def fake_lifespan(app: object):
        app.state.runtime = object()  # type: ignore[attr-defined]
        yield

    monkeypatch.setattr(audio8_app.app.router, "lifespan_context", fake_lifespan)
    monkeypatch.setattr(audio8_app, "synthesize_wav", lambda actual, text, voice: b"RIFFtest")

    with TestClient(audio8_app.app) as client:
        assert client.get("/health").json() == {"status": "ok"}

        response = client.post("/synthesize", json={"text": "Hallo"})
        assert response.status_code == 200
        assert response.headers["content-type"] == "audio/wav"
        assert response.content == b"RIFFtest"

        assert client.post("/synthesize", json={}).status_code == 422
