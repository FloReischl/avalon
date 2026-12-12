"""HTTP service for locally hosted faster-qwen3-tts."""

from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import AsyncIterator

import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException, Request, Response
from faster_qwen3_tts import FasterQwen3TTS
from pydantic import BaseModel

MODEL_CACHE = Path("/opt/models/qwen3-tts")
VOICES_DIR = Path(__file__).parent / "voices"
VOICE_NAMES = ("annett_moeller", "gabriele_pietermann", "josie", "luise_helm")


class QwenRuntime:
    def __init__(self) -> None:
        revision = (MODEL_CACHE / "refs" / "main").read_text(encoding="utf-8").strip()
        self.model = FasterQwen3TTS.from_pretrained(
            str(MODEL_CACHE / "snapshots" / revision),
            device="cuda:0", dtype=torch.bfloat16, local_files_only=True,
        )
        self.prompts = {
            name: self.model.model.create_voice_clone_prompt(
                ref_audio=str(VOICES_DIR / f"{name}.wav"),
                ref_text=(VOICES_DIR / f"{name}.txt").read_text(encoding="utf-8").strip(),
            )
            for name in VOICE_NAMES
        }


class SynthesisRequest(BaseModel):
    text: str
    voice: str = "josie"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.runtime = QwenRuntime()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/synthesize", response_class=Response)
def synthesize(request: SynthesisRequest, http_request: Request) -> Response:
    runtime = http_request.app.state.runtime
    if request.voice not in runtime.prompts:
        raise HTTPException(status_code=400, detail=f"Unknown voice: {request.voice}")
    wavs, sample_rate = runtime.model.generate_voice_clone(
        text=request.text,
        language="German",
        voice_clone_prompt=runtime.prompts[request.voice],
    )
    output = BytesIO()
    sf.write(output, wavs[0], sample_rate, format="WAV")
    return Response(content=output.getvalue(), media_type="audio/wav")
