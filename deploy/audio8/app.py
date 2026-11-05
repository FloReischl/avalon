"""HTTP service for the Audio8 CUDA text-to-speech model."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, AsyncIterator

import soundfile as sf
import torch
from fastapi import FastAPI, Request, Response
from pydantic import BaseModel
from transformers import AutoModel, AutoProcessor


MODEL_ID = "/opt/models/audio8"
PROFILE_PATH = Path(__file__).with_name("voice_profile.pt")


@dataclass(frozen=True)
class Audio8Runtime:
    processor: Any
    model: Any
    profile: dict[str, Any]


class SynthesisRequest(BaseModel):
    text: str


def load_runtime() -> Audio8Runtime:
    processor = AutoProcessor.from_pretrained(MODEL_ID, trust_remote_code=True, local_files_only=True)
    model = AutoModel.from_pretrained(
        MODEL_ID,
        trust_remote_code=True,
        dtype=torch.bfloat16,
    ).eval().to("cuda")
    profile = torch.load(PROFILE_PATH, weights_only=True)
    return Audio8Runtime(processor=processor, model=model, profile=profile)


def synthesize_wav(runtime: Audio8Runtime, text: str) -> bytes:
    inputs = runtime.processor(
        text=[text],
        reference_codes=[runtime.profile["reference_codes"]],
        reference_text=[runtime.profile["reference_text"]],
        return_tensors="pt",
    )
    inputs = {name: value.to("cuda") for name, value in inputs.items()}

    with torch.inference_mode():
        output = runtime.model.generate(
            **inputs,
            max_new_tokens=1024,
            temperature=0.8,
            top_p=0.95,
            top_k=50,
            do_sample=True,
            return_dict_in_generate=True,
        )
        waveforms, waveform_lengths = runtime.model.decode_audio(output.codes)

    audio = waveforms[0, : int(waveform_lengths[0])].float().cpu().numpy()
    wav = BytesIO()
    sf.write(wav, audio, runtime.model.config.codec_sample_rate, format="WAV")
    return wav.getvalue()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.runtime = load_runtime()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/synthesize", response_class=Response)
def synthesize(request: SynthesisRequest, http_request: Request) -> Response:
    wav = synthesize_wav(http_request.app.state.runtime, request.text)
    return Response(content=wav, media_type="audio/wav")
