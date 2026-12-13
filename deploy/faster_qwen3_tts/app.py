"""HTTP service for locally hosted faster-qwen3-tts."""

from contextlib import asynccontextmanager
from io import BytesIO
import logging
from pathlib import Path
import struct
from typing import AsyncIterator

import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from faster_qwen3_tts import FasterQwen3TTS
from pydantic import BaseModel

MODEL_CACHE = Path("/opt/models/qwen3-tts")
VOICES_DIR = Path(__file__).parent / "voices"
logger = logging.getLogger(__name__)


class QwenRuntime:
    def __init__(self) -> None:
        revision = (MODEL_CACHE / "refs" / "main").read_text(encoding="utf-8").strip()
        self.model = FasterQwen3TTS.from_pretrained(
            str(MODEL_CACHE / "snapshots" / revision),
            device="cuda:0", dtype=torch.bfloat16, local_files_only=True,
        )
        self.prompts = {
            wav.stem: self.model.model.create_voice_clone_prompt(
                ref_audio=str(wav),
                ref_text=wav.with_suffix(".txt").read_text(encoding="utf-8").strip(),
            )
            for wav in sorted(VOICES_DIR.glob("*.wav"))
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


@app.post("/synthesize_streaming")
def synthesize_streaming(request: SynthesisRequest, http_request: Request) -> Response:
    runtime = http_request.app.state.runtime
    if request.voice not in runtime.prompts:
        raise HTTPException(status_code=400, detail=f"Unknown voice: {request.voice}")
    def encode(chunk: tuple) -> bytes:
        audio, sample_rate, _ = chunk
        output = BytesIO()
        sf.write(output, audio, sample_rate, format="WAV")
        data = output.getvalue()
        return struct.pack("!I", len(data)) + data

    chunks = None
    try:
        chunks = runtime.model.generate_voice_clone_streaming(
            text=request.text,
            language="German",
            voice_clone_prompt=runtime.prompts[request.voice],
        )
        first = encode(next(chunks))
    except Exception as exc:
        if chunks is not None:
            chunks.close()
        logger.exception("Qwen TTS synthesis failed")
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc

    def stream():
        try:
            yield first
            for chunk in chunks:
                yield encode(chunk)
            yield struct.pack("!I", 0)
        except Exception as exc:
            logger.exception("Qwen TTS synthesis failed")
            detail = f"{type(exc).__name__}: {exc}".encode("utf-8")
            yield struct.pack("!II", 0xFFFFFFFF, len(detail)) + detail
        finally:
            chunks.close()

    return StreamingResponse(stream(), media_type="application/octet-stream")
