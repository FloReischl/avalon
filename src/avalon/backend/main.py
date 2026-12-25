"""FastAPI application entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from avalon.backend.api.router import api_router
from avalon.backend.config import configure_logging, settings
from avalon.backend.models_config import initialize_models_config
from avalon.backend.mcp.server import create_mcp_server
from avalon.backend.mcp.security import current_agent_id, current_non_interactive, current_invocation_id, agent_from_authorization
from avalon.backend.services.inference_queue import current_inference_turn, inference_queue
from avalon.backend.persistence.migrations import run_migrations
from avalon.backend.persistence.authorization_repository import AuthorizationRepository
from avalon.backend.persistence.database import create_database_engine, create_session_factory
from avalon.backend.persistence.chat_repository import ChatRepository
from avalon.backend.persistence.workflow_execution_repository import WorkflowExecutionRepository
from avalon.backend.persistence.web_read_history_repository import WebReadHistoryRepository
from avalon.backend.persistence.tool_call_repository import ToolCallRepository
from avalon.backend.services.tool_summary import ToolSummaryService
from avalon.backend.persistence.scheduled_task_repository import ScheduledTaskRepository
from avalon.backend.services.web_search import WebSearchService
from avalon.backend.services.web_content import WebContentService
from avalon.backend.state import get_avalon_state, initialize_avalon_state
from avalon.backend.runtime.ollama import OllamaRuntime
from avalon.backend.user_config import initialize_user_config
from avalon.backend.secrets_config import initialize_secrets_config
from avalon.backend.user_settings import initialize_user_settings
from avalon.backend.agents_config import initialize_agents_config, load_agents_config
from avalon.backend.workflows_config import initialize_workflows_config
from avalon.backend.services.workflows import WorkflowService
from avalon.backend.services.scheduled_tasks import ScheduledTaskScheduler
from avalon.backend.services.scheduled_task_executor import ScheduledTaskExecutor
from avalon.backend.services.chat import ChatService
from avalon.backend.services.tool_runner import ToolRunner
from avalon.backend.mcp.client import HttpMcpToolClient
from avalon.backend.persistence.memory_repository import MemoryRepository
from avalon.backend.services.memories import MemoryService
from avalon.backend.services.recall_memory import RecallMemoryService
from avalon.backend.services.embeddings import EmbeddingService
from avalon.backend.services.chat_summary import ChatSummaryService, summarize_dirty_chats
from avalon.backend.services.chat_embeddings import index_chat_embeddings
from avalon.backend.services.semantic_search import SemanticSearch
from avalon.backend.persistence.chat_embedding_repository import ChatEmbeddingRepository
from avalon.backend.persistence.scheduled_task_repository import EMBEDDING_TASK_NAME, SUMMARY_TASK_NAME


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Prepare persistent state before serving requests."""
    async with application.state.mcp.session_manager.run():
        try:
            initialize_secrets_config()
            user_config = initialize_user_config()
            user_settings = initialize_user_settings()
            models_config = initialize_models_config()
            agents_config = initialize_agents_config()
            initialize_workflows_config()
            state = initialize_avalon_state(
                user_config,
                models_config,
                agents_config,
            )
            state.think_support = await OllamaRuntime().get_think_support(state.current_llm)

            run_migrations()
            engine = create_database_engine()
            try:
                repository = AuthorizationRepository(create_session_factory(engine))
                repository.reconcile_agents_permissions(agents_config)
                factory = create_session_factory(engine)
                agent = ChatRepository(factory).get_agent_by_key(user_config.chat.agent_key)
                task_repository = ScheduledTaskRepository(factory)
                task_repository.ensure_summary_task(agent.id)
                task_repository.ensure_embedding_task(agent.id)
            finally:
                engine.dispose()
            application.state.scheduled_task_scheduler.start()
        except Exception:
            logger.exception("[startup] backend initialization failed")
            raise

        try:
            yield
        finally:
            await application.state.scheduled_task_scheduler.stop()
            application.state.workflow_engine.dispose()
            from avalon.backend.api.routes.tts import get_tts_service

            await get_tts_service().unload()


class StderrExceptionMiddleware:
    """Log uncaught backend exceptions with their full traceback."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        try:
            await self.app(scope, receive, send)
        except Exception:
            logger.exception("[unhandled] uncaught exception in request handler")
            raise


class AgentBearerMiddleware:
    """Resolve the local bearer token for mounted MCP requests."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/mcp"):
            await self.app(scope, receive, send)
            return

        import time

        method = scope.get("method", "?")
        path = scope.get("path", "?")
        started = time.perf_counter()
        status_code = None

        async def logging_send(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            authorization = dict(scope["headers"]).get(
                b"authorization", b""
            ).decode("ascii")
            agent_id = agent_from_authorization(authorization)

        except (HTTPException, UnicodeDecodeError) as exc:
            detail = (
                exc.detail
                if isinstance(exc, HTTPException)
                else "Invalid bearer token."
            )
            logger.warning(
                "[mcp] authorization failed: %s %s: %s",
                method, path, detail,
            )
            await JSONResponse(
                {"detail": detail}, status_code=401
            )(scope, receive, logging_send)
            return

        token = current_agent_id.set(agent_id)
        non_interactive_token = current_non_interactive.set(
            dict(scope["headers"]).get(b"x-avalon-non-interactive") == b"true"
        )
        invocation_token = current_invocation_id.set(
            dict(scope["headers"]).get(b"x-avalon-invocation-id", b"").decode("ascii") or None
        )
        completed_turns = []
        scope["avalon.completed_mcp_turns"] = completed_turns

        try:
            await self.app(scope, receive, logging_send)

        except Exception:
            logger.exception(
                "[mcp] request failed: %s %s agent=%s",
                method, path, agent_id,
            )
            raise

        finally:
            try:
                for turn in completed_turns:
                    turn_token = current_inference_turn.set(turn)
                    try:
                        await turn.finish()
                    finally:
                        current_inference_turn.reset(turn_token)
                        inference_queue.release(turn, True)
            finally:
                current_agent_id.reset(token)
                current_non_interactive.reset(non_interactive_token)
                current_invocation_id.reset(invocation_token)
                logger.info(
                    "[mcp] %s %s -> %s (%.1f ms) agent=%s",
                    method,
                    path,
                    status_code if status_code is not None else "no response",
                    (time.perf_counter() - started) * 1000,
                    agent_id,
                )


class InferenceQueueMiddleware:
    """Hold one queue slot for an entire chat or standalone LLM response."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if (scope["type"] != "http" or scope.get("method") != "POST"
                or scope.get("path") not in {"/api/v1/chat", "/api/v1/llm/text"}):
            await self.app(scope, receive, send)
            return
        invocation_id = dict(scope["headers"]).get(b"x-avalon-invocation-id", b"").decode("ascii") or None
        logger.debug("Queue request: HTTP %s invocation=%s", scope.get("path"), invocation_id)
        messages = []
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            messages.append(message)
            if not message.get("more_body", False):
                break

        acquire = asyncio.create_task(inference_queue.acquire(invocation_id))
        disconnect = asyncio.create_task(receive())
        try:
            done, _ = await asyncio.wait({acquire, disconnect}, return_when=asyncio.FIRST_COMPLETED)
            if disconnect in done and disconnect.result()["type"] == "http.disconnect":
                if acquire.done():
                    turn, owner = acquire.result()
                    inference_queue.release(turn, owner)
                else:
                    acquire.cancel()
                    await asyncio.gather(acquire, return_exceptions=True)
                return
            turn, owner = await acquire
        except BaseException:
            if not acquire.done():
                acquire.cancel()
                await asyncio.gather(acquire, return_exceptions=True)
            elif not acquire.cancelled() and acquire.exception() is None:
                turn, owner = acquire.result()
                inference_queue.release(turn, owner)
            disconnect.cancel()
            await asyncio.gather(disconnect, return_exceptions=True)
            raise

        async def queued_receive():
            if messages:
                return messages.pop(0)
            return await disconnect

        token = current_inference_turn.set(turn)
        try:
            await self.app(scope, queued_receive, send)
        finally:
            try:
                if owner:
                    await turn.finish()
            finally:
                current_inference_turn.reset(token)
                inference_queue.release(turn, owner)
                disconnect.cancel()
                await asyncio.gather(disconnect, return_exceptions=True)

async def require_api_agent(request: Request) -> None:
    """Resolve the bearer agent for API routes where identity matters."""
    path = request.url.path
    if (
        not path.startswith("/api/v1/")
        or path in {
            "/api/v1/ui/config",
            "/api/v1/ui/token",
            "/api/v1/ui/settings",
            "/api/v1/events",
            "/api/v1/agents",
        }
        or path.startswith("/api/v1/assets/")
        or (path.endswith("/download") and path.startswith("/api/v1/attachments/"))
    ):
        return
    agent_id = agent_from_authorization(request.headers.get("Authorization"))
    request.scope["avalon.agent_id"] = agent_id


def create_app() -> FastAPI:
    """Create the backend application."""
    configure_logging()

    application = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        dependencies=[Depends(require_api_agent)],
    )
    application.add_middleware(AgentBearerMiddleware)
    application.add_middleware(InferenceQueueMiddleware)
    application.add_middleware(StderrExceptionMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_dev_origin, "tauri://localhost"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
        expose_headers=["X-Avalon-TTS-Playback-ID"],

    )
    application.include_router(api_router)
    workflow_engine = create_database_engine()
    workflow_session_factory = create_session_factory(workflow_engine)
    web_history = WebReadHistoryRepository(workflow_session_factory)
    tool_results = ToolCallRepository(workflow_session_factory)
    models_config = initialize_models_config()
    mcp = create_mcp_server(
        web_content_service=WebContentService(web_history),
        web_search_service=WebSearchService(history=web_history),
        tool_results=tool_results,
        tool_summary=ToolSummaryService(tool_results),
        workflow_service=WorkflowService(
            repository=WorkflowExecutionRepository(workflow_session_factory),
            chat_repository=ChatRepository(workflow_session_factory),
        ),
        memory_service=MemoryService(
            MemoryRepository(workflow_session_factory),
            EmbeddingService.from_models_config(models_config),
        ),
        recall_service=RecallMemoryService(
            ChatRepository(workflow_session_factory),
            SemanticSearch(models_config, EmbeddingService.from_models_config(models_config),
                           ChatEmbeddingRepository(workflow_session_factory)),
        ),
        recall_repository=ChatRepository(workflow_session_factory),
    )
    application.state.workflow_engine = workflow_engine
    async def execute_scheduled_task(task, chat_id):
        logger.debug("Queue request: scheduled task id=%s name=%s type=%s", task.id, task.name, task.task_type)
        turn, owner = await inference_queue.acquire()
        token = current_inference_turn.set(turn)
        try:
            await execute_scheduled_task_inner(task, chat_id)
            await turn.finish()
        finally:
            current_inference_turn.reset(token)
            inference_queue.release(turn, owner)

    async def execute_scheduled_task_inner(task, chat_id):
        if task.task_type == "system":
            if task.name == SUMMARY_TASK_NAME:
                await summarize_dirty_chats(
                    ChatRepository(workflow_session_factory), ChatSummaryService(OllamaRuntime())
                )
            elif task.name == EMBEDDING_TASK_NAME:
                await index_chat_embeddings(
                    ChatEmbeddingRepository(workflow_session_factory),
                    EmbeddingService.from_models_config(models_config),
                )
            else:
                raise RuntimeError(f"Unknown system task: {task.name}")
            return
        state = get_avalon_state()
        default_model = state.get_llm("default")
        assert default_model is not None
        think_support = await OllamaRuntime().get_think_support(default_model)
        task_runtime = OllamaRuntime(model=default_model, think_support=think_support)
        turn = current_inference_turn.get()
        if turn is not None:
            turn.runtime = task_runtime
            turn.think_mode = default_model.think_mode if think_support and default_model.think_mode != "auto" else None
        tool_runner = (
            ToolRunner(
                task_runtime,
                lambda agent_id, task_chat_id: HttpMcpToolClient(
                    agent_id, task_chat_id, non_interactive=True
                ),
                ChatRepository(workflow_session_factory),
            )
            if default_model.tool_support else None
        )
        executor = ScheduledTaskExecutor(
            ChatService(
                task_runtime, ChatRepository(workflow_session_factory),
                tool_runner=tool_runner, agents=state.agents,
                model_key_provider=lambda: default_model.key,
            ),
            WorkflowService(
                repository=WorkflowExecutionRepository(workflow_session_factory),
                chat_repository=ChatRepository(workflow_session_factory),
            ),
            workflow_session_factory,
            think_mode=default_model.think_mode if think_support else None,
        )
        await executor(task, chat_id)

    application.state.scheduled_task_scheduler = ScheduledTaskScheduler(
        ScheduledTaskRepository(workflow_session_factory),
        ChatRepository(workflow_session_factory),
        execute_scheduled_task,
        default_model_provider=lambda: ("default", get_avalon_state().get_llm("default").think_mode),
    )
    application.state.mcp = mcp
    application.mount(
        "/mcp",
        mcp.streamable_http_app(
            streamable_http_path="/",
            host=initialize_user_config().hosting.host,
        ),
    )
    return application


app = create_app()
