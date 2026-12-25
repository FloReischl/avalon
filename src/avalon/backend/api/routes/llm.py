"""Local LLM inference and model selection endpoints."""

import logging

from fastapi import APIRouter, HTTPException, status

from avalon.shared.api_schemas import (
    LlmModelResponse,
    LlmStatusResponse,
    LlmTextRequest,
    LlmTextResponse,
    SetLlmRequest,
)
from avalon.backend.commands.llm_set import (
    LlmCommand,
    LlmSwitchConflictError,
    UnknownLlmError,
)
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.backend.state import get_avalon_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/llm", tags=["llm"])


def model_status() -> LlmStatusResponse:
    """Return the current process-local model selection."""
    state = get_avalon_state()
    return LlmStatusResponse(
        active_model=state.current_llm.key,
        think_support=state.think_support,
        think_mode=state.current_llm.think_mode if state.think_support else None,
        models=[
            LlmModelResponse(key=model.key, model=model.model)
            for model in state.llms
            if model.visible
        ],
    )


@router.get("", response_model=LlmStatusResponse)
async def get_llm(key: str | None = None) -> LlmStatusResponse:
    """Return selectable configured models and the active model."""
    result = model_status()
    if key is not None:
        model = get_avalon_state().get_llm(key)
        if model is None:
            raise HTTPException(status_code=400, detail=f"Unknown LLM: '{key}'.")
        result.active_model = model.key
        result.think_support = await OllamaRuntime().get_think_support(model)
        result.think_mode = model.think_mode if result.think_support else None
    return result


@router.put("", response_model=LlmStatusResponse)
async def set_llm(request: SetLlmRequest) -> LlmStatusResponse:
    """Switch the process-local model through the command's shared operation."""
    state = get_avalon_state()
    command = LlmCommand(state, OllamaRuntime(lambda: state))

    try:
        await command.switch(request.key)
    except UnknownLlmError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except LlmSwitchConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.exception("[llm] model switch failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LLM model switch failed.",
        ) from exc

    return model_status()


@router.post("/text", response_model=LlmTextResponse)
async def generate_text(request: LlmTextRequest) -> LlmTextResponse:
    """Run non-streaming text inference without chat state or persistence."""
    messages = [
        {"role": message.role, "content": message.content}
        for message in request.messages
    ]

    try:
        runtime = OllamaRuntime()
        if request.model_key is not None:
            model = get_avalon_state().get_llm(request.model_key)
            if model is None:
                raise HTTPException(status_code=400, detail=f"Unknown LLM: '{request.model_key}'.")
            think_support = await runtime.get_think_support(model)
            runtime = OllamaRuntime(model=model, think_support=think_support, use_model_think_default=False)
        turn = current_inference_turn.get()
        if turn is not None and turn.runtime is None:
            if request.model_key is None:
                state = get_avalon_state()
                turn.runtime = OllamaRuntime(
                    model=state.current_llm, think_support=state.think_support,
                    use_model_think_default=False,
                )
            else:
                turn.runtime = runtime
            turn.think_mode = request.think_mode
        content = await runtime.generate_text_messages(
            messages, think_mode=request.think_mode, output_json_schema=request.output_json_schema
        )
    except RuntimeError as exc:
        logger.exception("[llm] text inference failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM text inference failed.",
        ) from exc

    return LlmTextResponse(content=content)
