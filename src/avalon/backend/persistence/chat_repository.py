"""Persistent chat and message operations."""

import re
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser

from sqlalchemy import case, delete, exists, func, or_, select, text, update
from sqlalchemy.orm import Session, selectinload, selectin_polymorphic, sessionmaker

from avalon.backend.user_config import get_user_config
from avalon.backend.persistence.models import Agent, Attachment, Chat, ChatToolCallResult, Message, TechnicalMessage, TextMessage
from avalon.backend.services.chat_events import get_chat_event_manager


def _next_summary_revision():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return case(
        (Chat.updated_at >= now, func.strftime("%Y-%m-%d %H:%M:%f", Chat.updated_at, "+1 second") + "000"),
        else_=now,
    )


class _PlainTextParser(HTMLParser):
    """Extract text from persisted message HTML for a safe search snippet."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _plain_text(content: str) -> str:
    parser = _PlainTextParser()
    parser.feed(content)
    parser.close()
    return "".join(parser.parts)


def _normalize_for_search(value: str) -> tuple[str, list[int]]:
    """Mirror unicode61 diacritic removal while retaining source positions."""
    normalized: list[str] = []
    positions: list[int] = []
    for index, character in enumerate(value):
        for decomposed in unicodedata.normalize("NFD", character):
            if unicodedata.category(decomposed) == "Mn":
                continue
            folded = decomposed.casefold()
            normalized.extend(folded)
            positions.extend([index] * len(folded))
    return "".join(normalized), positions


class ChatHistoryChangedError(RuntimeError):
    """Raised when a deletion snapshot is no longer current."""



class ChatRepository:
    """Store and retrieve persistent Avalon conversations."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @property
    def session_factory(self) -> sessionmaker[Session]:
        """Expose the shared factory for collaborating repositories."""
        return self._session_factory

    def create_chat(
        self, title: str, agent_id: int | None = None, *,
        model_key: str | None = None, think_mode: bool | None = None,
    ) -> Chat:
        """Create one persistent chat."""
        normalized_title = self._validate_title(title)

        with self._session_factory() as session:
            chat = Chat(
                title=normalized_title,
                agent_id=self._resolve_agent_id(session, agent_id),
                model_key=model_key,
                think_mode=think_mode,
            )
            session.add(chat)
            session.commit()
            session.refresh(chat)
            get_chat_event_manager().publish()
            return chat

    def create_chat_with_message(
        self,
        title: str,
        role: str,
        content: str,
        agent_id: int | None = None,
        message_agent_id: int | None = None,
        *,
        model_key: str | None = None,
        think_mode: bool | None = None,
    ) -> Chat:
        """Create a chat and its first message atomically."""
        normalized_title = self._validate_title(title)
        self._validate_message(role, content)

        with self._session_factory() as session:
            resolved_agent_id = self._resolve_agent_id(session, agent_id)
            effective_message_agent_id = (
                message_agent_id
                if message_agent_id is not None
                else (resolved_agent_id if role == "assistant" else None)
            )
            chat = Chat(
                title=normalized_title,
                agent_id=resolved_agent_id,
                model_key=model_key,
                think_mode=think_mode,
                next_message_seq=2,
                is_summary_dirty=role in ("user", "assistant"),
            )
            message = TextMessage(
                chat=chat,
                role=role,
                content=content,
                seq=1,
                agent_id=effective_message_agent_id,
            )
            session.add_all([chat, message])
            session.commit()
            session.refresh(chat)
            get_chat_event_manager().publish()
            return chat

    def add_message(
        self,
        chat_id: int,
        role: str,
        content: str,
        agent_id: int | None = None,
        source_task_id: int | None = None,
        source_task_name: str | None = None,
        model_key: str | None = None,
        think_mode: bool | None = None,
    ) -> Message:
        """Append one complete message to a persistent chat."""
        self._validate_message(role, content)

        with self._session_factory() as session:
            values = dict(next_message_seq=Chat.next_message_seq + 1, is_summary_dirty=True, updated_at=_next_summary_revision())
            if model_key is not None:
                values.update(model_key=model_key, think_mode=think_mode)
            row = session.execute(
                update(Chat)
                .where(Chat.id == chat_id)
                .values(**values)
                .returning(Chat.next_message_seq, Chat.agent_id)
            ).one_or_none()
            if row is None:
                raise ValueError(f"Chat {chat_id} does not exist.")

            next_sequence, chat_agent_id = row
            effective_agent_id = (
                agent_id
                if agent_id is not None
                else (chat_agent_id if role == "assistant" else None)
            )

            message = TextMessage(
                chat_id=chat_id,
                role=role,
                content=content,
                seq=next_sequence - 1,
                agent_id=effective_agent_id,
                source_task_id=source_task_id,
                source_task_name=source_task_name,
            )
            session.add(message)
            if source_task_id is not None:
                session.execute(
                    update(Chat)
                    .where(Chat.id == chat_id, or_(Chat.task_unread_status.is_(None), Chat.task_unread_status != "error"))
                    .values(task_unread_status="unread")
                )
            session.commit()
            session.refresh(message)
            get_chat_event_manager().publish()
            return message

    def mark_task_error_unread(self, chat_id: int) -> None:
        with self._session_factory() as session:
            result = session.execute(
                update(Chat)
                .where(
                    Chat.id == chat_id,
                    or_(
                        Chat.task_unread_status.is_(None),
                        Chat.task_unread_status != "error",
                    ),
                )
                .values(task_unread_status="error")
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()

    def clear_task_unread(self, chat_id: int) -> None:
        with self._session_factory() as session:
            result = session.execute(
                update(Chat)
                .where(Chat.id == chat_id, Chat.task_unread_status.is_not(None))
                .values(task_unread_status=None)
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()

    def update_message_content(
        self,
        message_id: int,
        content: str,
    ) -> bool:
        """Replace the content of one existing message."""
        if not content:
            raise ValueError("Message content must not be empty.")

        with self._session_factory() as session:
            message = session.get(TextMessage, message_id)
            if message is None:
                return False

            message.content = content
            if message.role in ("user", "assistant"):
                session.execute(update(Chat).where(Chat.id == message.chat_id).values(
                    is_summary_dirty=True, updated_at=_next_summary_revision()
                ))
            session.commit()
            get_chat_event_manager().publish()
            return True

    def add_technical_message(
        self, chat_id: int, *, type: str, tool: str | None,
        display: bool, context: bool, messages: str,
        source_task_id: int | None = None, source_task_name: str | None = None,
    ) -> TechnicalMessage:
        """Append a technical message in the shared conversation sequence."""
        with self._session_factory.begin() as session:
            next_sequence = session.scalar(
                update(Chat).where(Chat.id == chat_id)
                .values(next_message_seq=Chat.next_message_seq + 1)
                .returning(Chat.next_message_seq)
            )
            message = TechnicalMessage(
                chat_id=chat_id, seq=next_sequence - 1, type=type, tool=tool,
                display=display, context=context, messages=messages,
                source_task_id=source_task_id, source_task_name=source_task_name,
            )
            session.add(message)
            session.flush()
        get_chat_event_manager().publish()
        return message

    def get_chat(self, chat_id: int) -> Chat | None:
        """Return one chat or None when it does not exist."""
        with self._session_factory() as session:
            return session.scalar(
                select(Chat)
                .where(Chat.id == chat_id)
                .options(selectinload(Chat.agent))
            )

    def get_agent_by_key(self, key: str) -> Agent | None:
        """Resolve one reconciled agent by its configured key."""
        with self._session_factory() as session:
            return session.scalar(select(Agent).where(Agent.key == key))

    def get_agent_by_id(self, agent_id: int) -> Agent | None:
        """Resolve one reconciled agent by persistent id."""
        with self._session_factory() as session:
            return session.get(Agent, agent_id)

    def list_agents(self) -> list[Agent]:
        """Return all reconciled agents ordered by id."""
        with self._session_factory() as session:
            return list(session.scalars(select(Agent).order_by(Agent.id)).all())

    def assign_agent(self, chat_id: int, agent_id: int) -> bool:
        """Atomically replace a chat agent."""
        with self._session_factory() as session:
            result = session.execute(
                update(Chat)
                .where(Chat.id == chat_id)
                .values(agent_id=agent_id)
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()
            return result.rowcount == 1

    def unload_agent(self, chat_id: int) -> bool:
        """Atomically restore the default agent."""
        with self._session_factory() as session:
            default_agent_key = get_user_config().chat.agent_key
            default_agent = session.scalar(select(Agent).where(Agent.key == default_agent_key))
            if default_agent is None:
                return False
            result = session.execute(
                update(Chat)
                .where(Chat.id == chat_id)
                .values(agent_id=default_agent.id)
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()
            return result.rowcount == 1

    def get_agent_id(self, chat_id: int) -> int | None:
        """Resolve the agent currently authorizing one chat."""
        with self._session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None:
                return None
            return None if chat is None else chat.agent_id

    def get_messages(self, chat_id: int) -> list[Message]:
        """Return the complete chat history in chronological order."""
        with self._session_factory() as session:
            statement = (
                select(Message)
                .where(Message.chat_id == chat_id)
                .order_by(Message.created_at, Message.id)
                .options(
                    selectin_polymorphic(Message, [TextMessage, TechnicalMessage]),
                    selectinload(TextMessage.attachments),
                    selectinload(TechnicalMessage.workflow_execution),
                    selectinload(Message.agent),
                )
            )
            return list(session.scalars(statement))

    def get_text_messages(self, chat_id: int) -> list[TextMessage]:
        """Return only normal text messages, for LLM context and titles."""
        with self._session_factory() as session:
            return list(session.scalars(
                select(TextMessage)
                .where(TextMessage.chat_id == chat_id)
                .order_by(TextMessage.seq)
            ))

    def list_dirty_summaries(self) -> list[tuple[int, str]]:
        with self._session_factory() as session:
            return list(session.execute(
                select(Chat.id, Chat.title).where(Chat.is_summary_dirty.is_(True)).order_by(Chat.id)
            ).all())

    def get_summary_snapshot(self, chat_id: int):
        with self._session_factory() as session:
            session.connection().exec_driver_sql("BEGIN")
            chat = session.get(Chat, chat_id)
            if chat is None or not chat.is_summary_dirty:
                return None
            messages = list(session.scalars(
                select(TextMessage).where(
                    TextMessage.chat_id == chat_id, TextMessage.role.in_(("user", "assistant"))
                ).order_by(TextMessage.seq)
            ))
            return chat.title, chat.updated_at, messages

    def store_summary(self, chat_id: int, revision: datetime, summary: str) -> None:
        with self._session_factory.begin() as session:
            session.execute(update(Chat).where(Chat.id == chat_id).values(
                summary=summary,
                is_summary_dirty=case((Chat.updated_at == revision, False), else_=Chat.is_summary_dirty),
            ))

    def get_llm_context_messages(self, chat_id: int) -> list[Message]:
        """Return normal messages and context-relevant technical messages."""
        with self._session_factory() as session:
            technical_messages = TechnicalMessage.__table__
            statement = (
                select(Message)
                .where(
                    Message.chat_id == chat_id,
                    or_(
                        Message.kind == "text",
                        exists(
                            select(technical_messages.c.message_id).where(
                                technical_messages.c.message_id == Message.id,
                                technical_messages.c.context.is_(True),
                                ~(
                                    (technical_messages.c.type == "tool_result")
                                    & technical_messages.c.tool.in_(("web.serp_search", "web.ai_search"))
                                ),
                            )
                        ),
                    ),
                )
                .order_by(Message.seq)
                .options(selectin_polymorphic(Message, [TextMessage, TechnicalMessage]))
            )
            return list(session.scalars(statement))

    def get_tool_result_context(self, chat_id: int, messages: list[Message]) -> str:
        from avalon.backend.persistence.tool_call_repository import ToolCallRepository
        from avalon.backend.services.tool_result_context import build_tool_result_context

        return build_tool_result_context(ToolCallRepository(self._session_factory), chat_id, messages)

    def get_message(self, chat_id: int, message_id: int) -> Message | None:
        """Return one message only when it belongs to the requested chat."""
        with self._session_factory() as session:
            return session.scalar(
                select(Message)
                .where(Message.chat_id == chat_id, Message.id == message_id)
                .options(selectin_polymorphic(Message, [TextMessage, TechnicalMessage]))
            )

    def has_active_workflow_execution(self, chat_id: int) -> bool:
        """Return whether this chat still has a running workflow."""
        from avalon.backend.persistence.models import WorkflowExecution

        with self._session_factory() as session:
            return session.scalar(
                select(exists().where(
                    WorkflowExecution.state.in_(("running", "pending")),
                    WorkflowExecution.progress_message_id == TechnicalMessage.message_id,
                    TechnicalMessage.message_id == Message.id,
                    Message.chat_id == chat_id,
                ))
            )

    def delete_messages_from(
        self,
        chat_id: int,
        selected_message_id: int,
        expected_compression_version: int,
        expected_next_message_seq: int,
        compressed_context: str,
        compressed_through_seq: int,
    ) -> bool:
        """Delete one suffix and atomically store its replacement context state."""
        with self._session_factory.begin() as session:
            # This no-op write is the short-lived SQLite write gate for the
            # commit phase.  It prevents a workflow or task from appending a
            # message between the snapshot checks below and the deletion.
            snapshot = session.execute(
                update(Chat)
                .where(
                    Chat.id == chat_id,
                    Chat.compression_version == expected_compression_version,
                    Chat.next_message_seq == expected_next_message_seq,
                )
                .values(next_message_seq=Chat.next_message_seq)
            )
            if snapshot.rowcount != 1:
                raise ChatHistoryChangedError("Chat history changed during deletion.")

            from avalon.backend.persistence.models import WorkflowExecution

            active_workflow = session.scalar(
                select(exists().where(
                    WorkflowExecution.state.in_(("running", "pending")),
                    WorkflowExecution.progress_message_id == TechnicalMessage.message_id,
                    TechnicalMessage.message_id == Message.id,
                    Message.chat_id == chat_id,
                ))
            )
            if active_workflow:
                raise ChatHistoryChangedError("Chat has an active operation.")

            selected = session.scalar(
                select(TextMessage).where(
                    TextMessage.chat_id == chat_id,
                    TextMessage.id == selected_message_id,
                )
            )
            if selected is None:
                return False
            has_relevant_messages = session.scalar(
                select(select(TextMessage.id).where(
                    TextMessage.chat_id == chat_id,
                    TextMessage.seq >= selected.seq,
                    TextMessage.role.in_(("user", "assistant")),
                ).exists())
            )
            session.execute(
                delete(Message).where(
                    Message.chat_id == chat_id,
                    Message.seq >= selected.seq,
                )
            )
            session.execute(
                delete(ChatToolCallResult).where(
                    ChatToolCallResult.chat_id == chat_id,
                    ChatToolCallResult.turn_seq >= selected.seq,
                )
            )
            result = session.execute(
                update(Chat)
                .where(
                    Chat.id == chat_id,
                    Chat.compression_version == expected_compression_version,
                )
                .values(
                    compressed_context=compressed_context,
                    compressed_through_seq=compressed_through_seq,
                    compression_version=expected_compression_version + 1,
                    compression_error_code=None,
                    is_summary_dirty=Chat.is_summary_dirty | has_relevant_messages,
                    updated_at=_next_summary_revision() if has_relevant_messages else Chat.updated_at,
                )
            )
            if result.rowcount != 1:
                raise ChatHistoryChangedError(
                    "Chat compression state changed during deletion."
                )
        get_chat_event_manager().publish()
        return True

    def get_attachments_for_messages(
        self, message_ids: list[int]
    ) -> dict[int, list[Attachment]]:
        """Return attachment metadata grouped by message id."""
        if not message_ids:
            return {}
        with self._session_factory() as session:
            messages = session.scalars(
                select(TextMessage)
                .where(TextMessage.id.in_(message_ids))
                .options(selectinload(TextMessage.attachments))
            )
            return {
                message.id: list(message.attachments)
                for message in messages
            }

    def get_context_messages(
        self,
        chat_id: int,
        limit: int = 100,
    ) -> list[TextMessage]:
        """Return the latest normal text messages in chronological order."""
        if limit < 1:
            raise ValueError("Context message limit must be positive.")

        with self._session_factory() as session:
            statement = (
                select(TextMessage)
                .where(TextMessage.chat_id == chat_id)
                .order_by(TextMessage.created_at.desc(), TextMessage.id.desc())
                .limit(limit)
            )
            messages = list(session.scalars(statement))
            messages.reverse()
            return messages

    def compare_and_set_compression_state(
        self,
        chat_id: int,
        expected_version: int,
        compressed_context: str,
        compressed_through_seq: int,
    ) -> bool:
        """Persist a compression result only if its snapshot is current."""
        with self._session_factory() as session:
            result = session.execute(
                update(Chat)
                .where(
                    Chat.id == chat_id,
                    Chat.compression_version == expected_version,
                    Chat.compression_error_code.is_(None),
                )
                .values(
                    compressed_context=compressed_context,
                    compressed_through_seq=compressed_through_seq,
                    compression_version=expected_version + 1,
                )
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()
            return result.rowcount == 1

    def set_compression_error_if_version(
        self,
        chat_id: int,
        expected_version: int,
        error_code: str,
    ) -> bool:
        """Persist a terminal compression error for a current job snapshot."""
        with self._session_factory() as session:
            result = session.execute(
                update(Chat)
                .where(
                    Chat.id == chat_id,
                    Chat.compression_version == expected_version,
                    Chat.compression_error_code.is_(None),
                )
                .values(compression_error_code=error_code)
            )
            session.commit()
            if result.rowcount == 1:
                get_chat_event_manager().publish()
            return result.rowcount == 1

    def search_recall_chats(
        self, query: str, current_chat_id: int, agent_id: int, since: datetime,
    ) -> list[dict]:
        """Search title and summary as one document, returning BM25 scores."""
        terms = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if not terms:
            return []
        expression = " AND ".join(f'"{term}"' for term in terms)
        with self._session_factory() as session:
            rows = session.execute(text("""
                SELECT chats.id AS chat_id, chats.title, chats.summary, chats.updated_at,
                       bm25(recall_chat_search) AS score
                FROM recall_chat_search JOIN chats ON chats.id = recall_chat_search.rowid
                WHERE recall_chat_search MATCH :expression AND chats.id != :current_chat_id
                  AND chats.agent_id = :agent_id AND chats.updated_at >= :since
                ORDER BY score, chats.id
            """), {"expression": expression, "current_chat_id": current_chat_id,
                    "agent_id": agent_id, "since": since}).mappings().all()
            return [dict(row) for row in rows]

    def search_recall_messages(
        self, query: str, current_chat_id: int, agent_id: int, since: datetime,
    ) -> list[dict]:
        """Search assistant messages and their immediately preceding user message."""
        terms = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if not terms:
            return []
        expression = " AND ".join(f'"{term}"' for term in terms)
        with self._session_factory() as session:
            session.execute(text("CREATE VIRTUAL TABLE temp.recall_turn_search USING fts5(user_content, agent_content)"))
            try:
                session.execute(text("""
                    INSERT INTO recall_turn_search(rowid, user_content, agent_content)
                    SELECT agent.id, COALESCE(user_text.content, ''), agent_text.content
                    FROM messages AS agent
                    JOIN text_messages AS agent_text ON agent_text.message_id = agent.id
                    JOIN chats ON chats.id = agent.chat_id
                    LEFT JOIN messages AS preceding ON preceding.id = (
                        SELECT prior.id FROM messages AS prior
                        WHERE prior.chat_id = agent.chat_id AND prior.seq < agent.seq
                        ORDER BY prior.seq DESC LIMIT 1
                    )
                    LEFT JOIN text_messages AS user_text
                        ON user_text.message_id = preceding.id AND user_text.role = 'user'
                    WHERE agent_text.role = 'assistant' AND chats.id != :current_chat_id
                      AND chats.agent_id = :agent_id AND agent.created_at >= :since
                """), {"current_chat_id": current_chat_id, "agent_id": agent_id, "since": since})
                rows = session.execute(text("""
                    SELECT agent.chat_id, agent.id AS agent_message_id,
                           user_text.message_id AS user_message_id, agent.created_at,
                           bm25(recall_turn_search) AS score
                    FROM recall_turn_search
                    JOIN messages AS agent ON agent.id = recall_turn_search.rowid
                    LEFT JOIN messages AS preceding ON preceding.id = (
                        SELECT prior.id FROM messages AS prior
                        WHERE prior.chat_id = agent.chat_id AND prior.seq < agent.seq
                        ORDER BY prior.seq DESC LIMIT 1
                    )
                    LEFT JOIN text_messages AS user_text
                        ON user_text.message_id = preceding.id AND user_text.role = 'user'
                    WHERE recall_turn_search MATCH :expression
                    ORDER BY score, agent.id
                """), {"expression": expression}).mappings().all()
                return [dict(row) for row in rows]
            finally:
                session.execute(text("DROP TABLE temp.recall_turn_search"))
                session.commit()

    def search_chats(self, query: str, sort: str = "relevance") -> list[dict]:
        """Return one ranked full-text search result for each matching chat."""
        terms = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if not terms:
            return []

        matched_terms: dict[int, set[int]] = {}
        documents: dict[tuple[int, int | None], dict] = {}
        with self._session_factory() as session:
            for index, term in enumerate(terms):
                expression = f'"{term.replace(chr(34), chr(34) * 2)}"*'
                rows = session.execute(text("""
                    SELECT chat_id, message_id, document_type, content,
                           bm25(chat_search, 1.0, 1.0, 1.0, 10.0, 1.0) AS score
                    FROM chat_search WHERE chat_search MATCH :expression
                """), {"expression": expression}).mappings()
                for row in rows:
                    chat_id = row["chat_id"]
                    matched_terms.setdefault(chat_id, set()).add(index)
                    key = (chat_id, row["message_id"])
                    document = documents.setdefault(key, {
                        "type": row["document_type"], "content": row["content"],
                        "terms": set(), "scores": [],
                    })
                    document["terms"].add(index)
                    document["scores"].append(row["score"])

            chat_ids = [chat_id for chat_id, found in matched_terms.items() if len(found) == len(terms)]
            if not chat_ids:
                return []
            last_message_at = func.max(Message.created_at).label("last_message_at")
            chat_rows = session.execute(
                select(Chat.id, Chat.title, last_message_at)
                .outerjoin(Message, Message.chat_id == Chat.id)
                .where(Chat.id.in_(chat_ids))
                .group_by(Chat.id)
            ).all()

        results = []
        for chat_id, title, last_at in chat_rows:
            chat_documents = [
                document for (document_chat_id, _), document in documents.items()
                if document_chat_id == chat_id
            ]
            relevance = min(score for document in chat_documents for score in document["scores"])
            message_documents = [document for document in chat_documents if document["type"] == "message"]
            best_message = min(
                message_documents,
                key=lambda document: (-len(document["terms"]), min(document["scores"])),
                default=None,
            )
            results.append({
                "chat_id": chat_id,
                "title": title,
                "snippet": self._search_snippet(best_message["content"], terms) if best_message else None,
                "last_message_at": last_at,
                "relevance": relevance,
            })
        if sort == "newest":
            results.sort(key=lambda result: (result["last_message_at"] is not None, result["last_message_at"], -result["chat_id"]), reverse=True)
        else:
            results.sort(key=lambda result: (
                result["relevance"],
                -(result["last_message_at"].timestamp() if result["last_message_at"] is not None else float("-inf")),
                result["chat_id"],
            ))
        for result in results:
            del result["relevance"]
        return results

    @staticmethod
    def _search_snippet(content: str | None, terms: list[str]) -> str | None:
        if content is None:
            return None

        plain_content = _plain_text(content)
        normalized_content, positions = _normalize_for_search(plain_content)
        normalized_terms = [_normalize_for_search(term)[0] for term in terms]
        match = re.search(
            "|".join(re.escape(term) for term in normalized_terms if term),
            normalized_content,
        )
        match_start = positions[match.start()] if match else 0
        start = max(0, match_start - 50)
        end = min(len(plain_content), start + 160)
        snippet = plain_content[start:end]
        if start:
            snippet = "…" + snippet
        if end < len(plain_content):
            snippet += "…"
        return snippet


    def list_chats(self) -> list[Chat]:
        """Return all chats ordered by most recent message activity."""
        with self._session_factory() as session:
            last_message_at = func.max(Message.created_at)
            statement = (
                select(Chat)
                .join(Message, Message.chat_id == Chat.id)
                .group_by(Chat.id)
                .order_by(last_message_at.desc(), Chat.id.desc())
                .options(selectinload(Chat.agent))
            )
            return list(session.scalars(statement))

    def rename_chat(self, chat_id: int, title: str) -> Chat | None:
        """Rename a chat and permanently mark its title as manual."""
        normalized_title = self._validate_title(title)

        with self._session_factory() as session:
            chat = session.scalar(
                select(Chat)
                .where(Chat.id == chat_id)
                .options(selectinload(Chat.agent))
            )
            if chat is None:
                return None

            if chat.title != normalized_title:
                chat.is_summary_dirty = True
                chat.updated_at = _next_summary_revision()
            chat.title = normalized_title
            chat.title_is_manual = True
            session.commit()
            session.refresh(chat)
            get_chat_event_manager().publish()
            return chat

    def set_pinned(self, chat_id: int, pinned: bool) -> Chat | None:
        """Persist the pinned state of one chat."""
        with self._session_factory() as session:
            chat = session.scalar(
                select(Chat)
                .where(Chat.id == chat_id)
                .options(selectinload(Chat.agent))
            )
            if chat is None:
                return None

            chat.pinned = pinned
            session.commit()
            session.refresh(chat)
            get_chat_event_manager().publish()
            return chat

    def claim_auto_title_attempt(self, chat_id: int) -> bool:
        """Atomically claim the one allowed automatic-title attempt."""

        with self._session_factory() as session:
            chat = session.get(Chat, chat_id)
            if (
                chat is None
                or chat.title_is_manual
                or chat.auto_title_attempted
            ):
                return False

            chat.auto_title_attempted = True
            session.commit()
            get_chat_event_manager().publish()
            return True

    def set_auto_title(self, chat_id: int, title: str) -> bool:
        """Store a generated title unless a manual title now exists."""
        normalized_title = self._validate_title(title)

        with self._session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None or chat.title_is_manual:
                return False

            if chat.title != normalized_title:
                chat.is_summary_dirty = True
                chat.updated_at = _next_summary_revision()
            chat.title = normalized_title
            session.commit()
            get_chat_event_manager().publish()
            return True

    def delete_chat(self, chat_id: int) -> bool:
        """Physically delete a chat and its messages."""
        with self._session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None:
                return False

            session.delete(chat)
            session.commit()
            get_chat_event_manager().publish()
            return True

    @staticmethod
    def _resolve_agent_id(session: Session, agent_id: int | None) -> int:
        """Use the reconciled default agent for ordinary chats."""
        if agent_id is not None:
            return agent_id
        try:
            default_agent_key = get_user_config().chat.agent_key
        except RuntimeError:
            default_agent_key = "default"
        agent = session.scalar(select(Agent).where(Agent.key == default_agent_key))
        if agent is None:
            raise RuntimeError("The default agent has not been reconciled.")
        return agent.id

    @staticmethod
    def _validate_message(role: str, content: str) -> None:
        """Validate persistent message invariants."""
        if role not in {"user", "assistant"}:
            raise ValueError("Message role must be 'user' or 'assistant'.")

        if not content:
            raise ValueError("Message content must not be empty.")

    @staticmethod
    def _validate_title(title: str) -> str:
        """Normalize and validate a persistent chat title."""
        normalized = title.strip()

        if not normalized:
            raise ValueError("Chat title must not be empty.")

        if len(normalized) > 200:
            raise ValueError("Chat title must not exceed 200 characters.")

        return normalized
