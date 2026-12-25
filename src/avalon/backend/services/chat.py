"""Text-chat application service."""

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from avalon.backend.agents_config import AgentConfig
from avalon.backend.commands import CommandContext, CommandRegistry, CommandRequest, parse_command
from avalon.backend.persistence.chat_repository import ChatHistoryChangedError, ChatRepository
from avalon.backend.persistence.models import TextMessage

from avalon.backend.user_config import get_user_config
from avalon.backend.runtime.base import ModelRuntime
from avalon.backend.services.context_compression import (
    ContextCompressionService,
    build_active_context,
    parse_compressed_context,
)
from avalon.backend.services.chat_operations import chat_operations
from avalon.backend.services.tool_runner import ToolRunner
from avalon.backend.services.inference_queue import current_inference_turn
from avalon.backend.models_config import get_models_config
from avalon.backend.services.think_mode_decision import ThinkModeDecision, previous_text_turn

logger = logging.getLogger(__name__)


class ChatNotFoundError(Exception):
    """Raised when a requested persistent chat does not exist."""


class ChatCompressionFailedError(Exception):
    """Raised when a chat has reached its terminal compression error state."""


class ChatAgentUnavailableError(Exception):
    """Raised when a new chat selects an unavailable agent."""


class ChatMessageNotFoundError(Exception):
    """Raised when a message is absent from the requested chat."""


class ChatMessageDeletionError(ValueError):
    """Raised when a message cannot form a valid deletion boundary."""


class ChatBusyError(Exception):
    """Raised when a workflow is still active for a chat."""


@dataclass(frozen=True, slots=True)
class ChatTurn:
    """Prepared persistent chat turn ready for response generation."""

    chat_id: int
    messages: list[dict[str, str]]
    command_response: str | None = None
    command_request: CommandRequest | None = None
    authorization_source_label: str = "Chat: Unbenannt"
    think_mode: bool | str | None = None


class ChatService:
    """Coordinate persistent text-chat turns and model generation."""

    def __init__(
        self,
        runtime: ModelRuntime,
        repository: ChatRepository,
        command_registry: CommandRegistry | None = None,
        compression_service: ContextCompressionService | None = None,
        task_scheduler: Callable[[Any], Any] | None = None,
        tool_runner: ToolRunner | None = None,
        agents: tuple[AgentConfig, ...] = (),
        model_key_provider: Callable[[], str] | None = None,
    ) -> None:

        self._model_key_provider = model_key_provider
        self._runtime = runtime
        self._repository = repository

        self._agents = agents
        self._command_registry = command_registry or CommandRegistry()
        self._compression_service = compression_service or ContextCompressionService(
            runtime,
            repository,
            agents,
        )

        self._task_scheduler = task_scheduler or asyncio.create_task
        self._compression_tasks: set[asyncio.Task[object]] = set()
        self._tool_runner = tool_runner

    def start_turn(
        self,
        chat_id: int | None,
        message: str,
        agent_key: str | None = None,
        *,
        think_mode: bool | str | None = None,
    ) -> ChatTurn:
        """Persist the user input and prepare bounded model context."""
        if chat_id is None:
            title = datetime.now().strftime("New %Y-%m-%d %H:%M:%S")
            if agent_key is None:
                try:
                    agent_key = get_user_config().chat.agent_key
                except RuntimeError:
                    agent_key = "default"
            if not any(
                configured.key.casefold() == agent_key.casefold()
                for configured in self._agents
            ):
                raise ChatAgentUnavailableError("Selected chat agent is unavailable.")
            agent = self._repository.get_agent_by_key(agent_key)
            if agent is None:
                raise RuntimeError("Selected chat agent is missing.")
            chat = self._repository.create_chat_with_message(
                title,
                "user",
                message,
                agent.id,
                model_key=self._model_key_provider() if self._model_key_provider else None,
                think_mode=None if think_mode == "auto" else think_mode,
            )
            chat_id = chat.id
        else:
            chat = self._repository.get_chat(chat_id)
            if chat is None:
                raise ChatNotFoundError(f"Chat {chat_id} does not exist.")
            if chat.compression_error_code is not None:
                raise ChatCompressionFailedError(
                    chat.compression_error_code
                )

            self._repository.add_message(chat_id, "user", message)

        command_request = parse_command(message)
        if command_request is not None:
            command_request = self._command_registry.match(command_request)
        if command_request is not None:
            return ChatTurn(
                chat_id=chat_id,
                messages=[],
                command_request=command_request,
            )

        chat = self._repository.get_chat(chat_id)
        assert chat is not None
        context = self._repository.get_llm_context_messages(chat_id)
        messages = build_active_context(
            context,
            parse_compressed_context(chat.compressed_context),
            chat.compressed_through_seq,
            self._context_identity(chat.agent_id),
            tool_context=self._repository.get_tool_result_context(chat_id, context),
        )

        return ChatTurn(
            chat_id=chat_id,
            messages=messages,
            authorization_source_label=self._authorization_source_label(chat.title),
        )

    async def stream_response(
        self,
        turn: ChatTurn,
    ) -> AsyncIterator[str]:
        """Stream a response and persist it only after successful completion."""
        if turn.command_response is not None:
            yield turn.command_response
            agent_id = self._repository.get_agent_id(turn.chat_id)
            self._repository.add_message(
                turn.chat_id,
                "assistant",
                turn.command_response,
                agent_id=agent_id,
            )
            return

        if turn.command_request is not None:
            command_response = await self._command_registry.execute(
                turn.command_request,
                CommandContext(chat_id=turn.chat_id),
            )

            yield command_response
            agent_id = self._repository.get_agent_id(turn.chat_id)
            self._repository.add_message(
                turn.chat_id,
                "assistant",
                command_response,
                agent_id=agent_id,
            )
            return

        model_key = self._model_key_provider() if self._model_key_provider else None
        response_chunks: list[str] = []

        selected_think_mode = turn.think_mode
        resolved_think_mode = selected_think_mode
        if selected_think_mode == "auto":
            history = self._repository.get_text_messages(turn.chat_id)
            resolved_think_mode = await ThinkModeDecision(get_models_config()).decide(
                history[-1].content, previous_text_turn(history)
            )
            inference_turn = current_inference_turn.get()
            if inference_turn is not None:
                inference_turn.think_mode = resolved_think_mode

        if self._tool_runner is not None:
            agent_id = self._repository.get_agent_id(
                turn.chat_id
            )
            assert agent_id is not None
            chunks = self._tool_runner.stream_response(
                agent_id, turn.messages, turn.authorization_source_label, turn.chat_id,
                **({"think_mode": resolved_think_mode} if resolved_think_mode is not None else {}),
            )

        else:
            chunks = self._runtime.generate_text_stream(
                turn.messages, **({"think": resolved_think_mode} if resolved_think_mode is not None else {})
            )

        async for chunk in chunks:
            response_chunks.append(chunk)
            yield chunk

        response = "".join(response_chunks)
        if response:
            agent_id = self._repository.get_agent_id(turn.chat_id)
            self._repository.add_message(
                turn.chat_id,
                "assistant",
                response,
                agent_id=agent_id,
                model_key=model_key,
                think_mode=None if selected_think_mode == "auto" else selected_think_mode,
                **({"preserve_think_mode": True} if selected_think_mode == "auto" else {}),
            )

    async def execute_task(
        self, chat_id: int, prompt: str, *, use_context: bool,
        source_task_id: int, source_task_name: str,
        think_mode: bool | str | None = None,
    ) -> None:
        """Run an internal task prompt without creating a user message."""
        operation = chat_operations.try_acquire_operation(chat_id)
        if operation is None:
            raise ChatBusyError("Chat has an active operation.")
        try:
            chat = self._repository.get_chat(chat_id)
            if chat is None:
                raise ChatNotFoundError(f"Chat {chat_id} does not exist.")
            if use_context and chat.compression_error_code is not None:
                raise ChatCompressionFailedError(chat.compression_error_code)
            context = self._repository.get_llm_context_messages(chat_id) if use_context else []
            messages = build_active_context(
                context,
                parse_compressed_context(chat.compressed_context) if use_context else [],
                chat.compressed_through_seq if use_context else 0,
                self._context_identity(chat.agent_id),
                tool_context=self._repository.get_tool_result_context(chat_id, context) if use_context else "",
            )
            messages.append({"role": "user", "content": prompt})
            resolved_think_mode = think_mode
            if think_mode == "auto":
                history = self._repository.get_text_messages(chat_id) if use_context else []
                resolved_think_mode = await ThinkModeDecision(get_models_config()).decide(
                    prompt, previous_text_turn([*history, {"role": "user", "content": prompt}])
                )
                inference_turn = current_inference_turn.get()
                if inference_turn is not None:
                    inference_turn.think_mode = resolved_think_mode
            agent_id = chat.agent_id
            assert agent_id is not None
            model_key = self._model_key_provider() if self._model_key_provider else None
            chunks = (
                self._tool_runner.stream_response(
                    agent_id, messages, self._authorization_source_label(chat.title), chat_id,
                    **({"think_mode": resolved_think_mode} if think_mode == "auto" else {}),
                )
                if self._tool_runner is not None
                else self._runtime.generate_text_stream(messages, **({"think": resolved_think_mode} if think_mode == "auto" else {}))
            )
            response = "".join([chunk async for chunk in chunks])
            if response:
                self._repository.add_message(
                    chat_id, "assistant", response, agent_id=agent_id,
                    source_task_id=source_task_id, source_task_name=source_task_name,
                    model_key=model_key,
                    think_mode=None if think_mode == "auto" else think_mode,
                    **({"preserve_think_mode": True} if think_mode == "auto" else {}),
                )
            if use_context:
                await self._compression_service.compress_if_needed(chat_id)
        finally:
            operation.release()

    async def delete_messages_from(self, chat_id: int, message_id: int) -> None:
        """Delete a user-message suffix and replace stale compressed context."""
        chat = self._repository.get_chat(chat_id)
        if chat is None:
            raise ChatNotFoundError(f"Chat {chat_id} does not exist.")
        selected = self._repository.get_message(chat_id, message_id)
        if selected is None:
            raise ChatMessageNotFoundError(
                f"Message {message_id} does not exist in chat {chat_id}."
            )
        if not isinstance(selected, TextMessage) or selected.role != "user":
            raise ChatMessageDeletionError("Deletion must start at a user message.")
        first_user = next(
            (message for message in self._repository.get_text_messages(chat_id)
             if message.role == "user"),
            None,
        )
        if first_user is not None and first_user.id == selected.id:
            raise ChatMessageDeletionError("The first user message cannot be deleted.")
        if self._repository.has_active_workflow_execution(chat_id):
            raise ChatBusyError("Chat has an active operation.")

        compressed_context = chat.compressed_context
        compressed_through_seq = chat.compressed_through_seq
        if chat.compressed_through_seq > 0:
            remaining = [
                message for message in self._repository.get_llm_context_messages(chat_id)
                if message.seq < selected.seq
            ]
            compressed_context, compressed_through_seq = (
                await self._compression_service.rebuild_from_original_messages(
                    chat, remaining
                )
            )
        try:
            self._repository.delete_messages_from(
                chat_id,
                selected.id,
                chat.compression_version,
                chat.next_message_seq,
                compressed_context,
                compressed_through_seq,
            )
        except ChatHistoryChangedError as exc:
            raise ChatBusyError(str(exc)) from exc

    def persist_stream_error(self, turn: ChatTurn, error: Exception) -> None:
        """Persist one safe visible error without leaking technical diagnostics."""
        del error
        agent_id = self._repository.get_agent_id(turn.chat_id)
        self._repository.add_message(
            turn.chat_id,
            "assistant",
            "Die Antwort konnte nicht erzeugt werden.",
            agent_id=agent_id,
        )

    def _context_identity(self, agent_id: int | None):
        if agent_id is None:
            raise RuntimeError("Chat has no assigned agent.")

        persisted_agent = self._repository.get_agent_by_id(agent_id)
        if persisted_agent is None:
            raise RuntimeError(f"Agent {agent_id} does not exist.")

        normalized = persisted_agent.key.casefold()
        configured_agent = next(
            (
                agent
                for agent in self._agents
                if agent.key.casefold() == normalized
            ),
            None,
        )
        if configured_agent is None:
            raise RuntimeError(
                f"Agent '{persisted_agent.key}' is not configured."
            )
        return configured_agent

    async def finalize_turn(self, turn: ChatTurn, *, generate_title: bool = True) -> None:
        """Run optional post-response work after the client receives done."""

        inference_turn = current_inference_turn.get()
        if inference_turn is not None:
            async def compress() -> None:
                try:
                    await self._compression_service.compress_if_needed(turn.chat_id)
                except Exception:
                    logger.exception("Chat compression failed for chat %s", turn.chat_id)

            async def title() -> None:
                try:
                    await self._try_auto_title(turn.chat_id)
                except Exception:
                    logger.exception("Chat title generation failed for chat %s", turn.chat_id)

            inference_turn.defer(compress)
            if generate_title and turn.command_response is None and turn.command_request is None:
                inference_turn.defer(title)
            return

        self._schedule_compression(turn.chat_id)

        if generate_title and turn.command_response is None and turn.command_request is None:
            try:
                await self._try_auto_title(turn.chat_id)
            except Exception:
                # Optional post-response work must never affect a completed turn.
                pass

    def _schedule_compression(self, chat_id: int) -> None:
        """Start compression without awaiting it in the completed turn path."""
        task = self._task_scheduler(
            self._compression_service.compress_if_needed(chat_id)
        )
        if isinstance(task, asyncio.Task):
            self._compression_tasks.add(task)
            task.add_done_callback(self._compression_tasks.discard)

    async def _try_auto_title(self, chat_id: int) -> None:
        """Attempt automatic title generation from the first two turns."""
        from avalon.backend.persistence.chat_repository import DEFAULT_TITLE_PATTERN

        chat = self._repository.get_chat(chat_id)
        if chat is None or not DEFAULT_TITLE_PATTERN.fullmatch(chat.title):
            return
        messages = self._repository.get_text_messages(chat_id)

        if len(messages) < 4:
            return

        messages = messages[:4]
        if [message.role for message in messages] != [
            "user",
            "assistant",
            "user",
            "assistant",
        ]:
            return

        title_context = "\n".join(
            f"{message.role}: {message.content}"
            for message in messages
        )
        title_prompt = [
            {
                "role": "user",
                "content": (
                    "Erzeuge einen kurzen, prägnanten Titel für den "
                    "folgenden Chat. Antworte ausschließlich mit dem Titel, "
                    "ohne Anführungszeichen, Präfix oder Erklärung. "
                    "Maximal 200 Zeichen.\n\n"
                    f"{title_context}"
                ),
            }
        ]

        try:
            chunks = [
                chunk
                async for chunk in self._runtime.generate_text_stream(
                    title_prompt
                )
            ]
            title = "".join(chunks).strip()

            if not title or len(title) > 200:
                return

            self._repository.set_auto_title(chat_id, title, chat.title)
        except Exception:
            # Automatic naming is optional and must never fail the chat turn.
            return

    @staticmethod
    def _authorization_source_label(title: str) -> str:
        """Create the compact chat label shown by the permission inbox."""
        compact = " ".join(title.split())
        return f"Chat: {compact[:60]}"
