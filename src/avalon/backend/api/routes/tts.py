"""Local text-to-speech HTTP endpoints."""

import logging
import struct
from contextlib import aclosing

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse


logger = logging.getLogger(__name__)


from avalon.shared.api_schemas import TtsPlaybackEndedRequest, TtsRequest
from avalon.backend.config import settings
from avalon.backend.services.tts import TtsBusyError, TtsService
from avalon.backend.tts.factory import create_tts_engine
from avalon.backend.api.routes.chats import get_authorization_repository
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.state import get_avalon_state


PLAYBACK_ID_HEADER = "X-Avalon-TTS-Playback-ID"

router = APIRouter(prefix="/tts", tags=["tts"])

_tts_service = TtsService(
    create_tts_engine(),
    idle_unload_seconds=settings.tts_idle_unload_seconds,
)


def get_tts_service() -> TtsService:
    """Return the process-local TTS service."""
    return _tts_service


def _voice(request: TtsRequest, http_request: Request, repository: AuthorizationRepository) -> str:
    agent_id = request.agent_id if request.agent_id is not None else http_request.scope["avalon.agent_id"]
    agent = repository.get_agent_by_id(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent does not exist.")
    config = get_avalon_state().get_agent(agent.key)
    if config is None:
        raise HTTPException(status_code=404, detail="Agent configuration does not exist.")
    return config.audio.voice


@router.post("")
async def synthesize_speech(
    request: TtsRequest,
    http_request: Request,
    service: TtsService = Depends(get_tts_service),
    repository: AuthorizationRepository = Depends(get_authorization_repository),
) -> Response:
    """Synthesize plain text and return one complete WAV response."""
    voice = _voice(request, http_request, repository)
    try:
        result = await service.synthesize(request.text, voice)
    except TtsBusyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Speech synthesis is already active.",
        ) from exc
    except ValueError as exc:
        logger.warning(
            "TTS request rejected: %s",
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TTS text is invalid.",
        ) from exc
    except RuntimeError as exc:
        logger.exception(
            "TTS synthesis failed."
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Speech synthesis failed.",
        ) from exc

    return Response(
        content=result.audio,
        media_type="audio/wav",
        headers={
            PLAYBACK_ID_HEADER: result.playback_id,
        },
    )


@router.post("/streaming")
async def synthesize_speech_streaming(
    request: TtsRequest,
    http_request: Request,
    service: TtsService = Depends(get_tts_service),
    repository: AuthorizationRepository = Depends(get_authorization_repository),
) -> Response:
    voice = _voice(request, http_request, repository)
    logger.debug("[audio-timing] TTS streaming synthesis requested characters=%d", len(request.text))
    try:
        result = await service.synthesize_streaming(request.text, voice)
    except TtsBusyError as exc:
        raise HTTPException(status_code=409, detail="Speech synthesis is already active.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="TTS text is invalid.") from exc
    except Exception as exc:
        logger.exception("TTS synthesis failed.")
        raise HTTPException(status_code=500, detail="Speech synthesis failed.") from exc

    async def stream():
        first_chunk = True
        try:
            async with aclosing(result.audio):
                async for audio in result.audio:
                    yield struct.pack("!I", len(audio)) + audio
                    if first_chunk:
                        logger.debug("[audio-timing] first TTS chunk sent playback_id=%s bytes=%d", result.playback_id, len(audio))
                        first_chunk = False
            logger.debug("[audio-timing] TTS stream finished playback_id=%s", result.playback_id)
            yield struct.pack("!I", 0)
        except Exception as exc:
            logger.exception("TTS streaming failed.")
            detail = f"{type(exc).__name__}: {exc}".encode("utf-8")
            yield struct.pack("!II", 0xFFFFFFFF, len(detail)) + detail

    return StreamingResponse(stream(), media_type="application/octet-stream", headers={PLAYBACK_ID_HEADER: result.playback_id})


@router.post(
    "/playback-ended",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def playback_ended(
    request: TtsPlaybackEndedRequest,
    service: TtsService = Depends(get_tts_service),
) -> Response:
    """Notify the backend that a frontend playback has stopped."""
    await service.playback_ended(request.playback_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
