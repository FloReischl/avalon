"""Snapshots and atomic persistence for chat search embeddings."""

import hashlib
from dataclasses import dataclass

import sqlite_vec
from sqlalchemy import text

from avalon.backend.config import settings


@dataclass(frozen=True)
class EmbeddingDocument:
    chat_id: int
    kind: str
    agent_message_id: int | None
    user_message_id: int | None
    content: str

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()


class ChatEmbeddingRepository:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    @staticmethod
    def _documents(session, chat_id=None):
        chats = session.execute(text("""
            SELECT id, title, summary FROM chats
            WHERE (:chat_id IS NULL OR id = :chat_id) ORDER BY id
        """), {"chat_id": chat_id}).mappings().all()
        turns = session.execute(text("""
            SELECT agent.chat_id, agent.id AS agent_id, previous_text.message_id AS user_id,
                   previous_text.content AS user_content, agent_text.content AS agent_content
            FROM messages AS agent
            JOIN text_messages AS agent_text ON agent_text.message_id = agent.id
            LEFT JOIN messages AS previous ON previous.id = (
                SELECT p.id FROM messages AS p
                WHERE p.chat_id = agent.chat_id AND p.seq < agent.seq
                ORDER BY p.seq DESC LIMIT 1
            )
            LEFT JOIN text_messages AS previous_text
                ON previous_text.message_id = previous.id AND previous_text.role = 'user'
            WHERE agent_text.role = 'assistant' AND (:chat_id IS NULL OR agent.chat_id = :chat_id)
            ORDER BY agent.chat_id, agent.seq
        """), {"chat_id": chat_id}).mappings().all()
        documents = [EmbeddingDocument(c["id"], "chat", None, None,
                                       f'{c["title"]}\n\n{c["summary"] or ""}') for c in chats]
        documents.extend(EmbeddingDocument(
            t["chat_id"], "turn", t["agent_id"], t["user_id"],
            f'{t["user_content"]}\n\n{t["agent_content"]}' if t["user_id"] is not None else t["agent_content"],
        ) for t in turns)
        return documents

    def pending(self):
        with self._session_factory() as session:
            documents = self._documents(session)
            stored = session.execute(text("""
                SELECT chat_id, document_type, agent_message_id, user_message_id, content_hash
                FROM chat_embedding_documents
            """)).mappings().all()
        hashes = {(r["chat_id"], r["document_type"], r["agent_message_id"]):
                  (r["user_message_id"], r["content_hash"]) for r in stored}
        return [d for d in documents if hashes.get((d.chat_id, d.kind, d.agent_message_id))
                != (d.user_message_id, d.content_hash)]

    def search(self, embedding, *, current_chat_id=None, agent_id=None, since=None):
        with self._session_factory() as session:
            rows = session.execute(text("""
                SELECT d.chat_id, d.document_type, d.agent_message_id, d.user_message_id,
                       c.title, c.updated_at, m.created_at,
                       (SELECT max(created_at) FROM messages WHERE chat_id = c.id) AS last_message_at,
                       COALESCE(u.content, a.content) AS snippet,
                       vec_distance_cosine(v.embedding, :embedding) AS distance
                FROM chat_embedding_documents d
                JOIN chat_embeddings v ON v.rowid = d.id
                JOIN chats c ON c.id = d.chat_id
                LEFT JOIN messages m ON m.id = d.agent_message_id
                LEFT JOIN text_messages u ON u.message_id = d.user_message_id
                LEFT JOIN text_messages a ON a.message_id = d.agent_message_id
                WHERE (:agent_id IS NULL OR c.agent_id = :agent_id)
                  AND (:current_chat_id IS NULL OR c.id != :current_chat_id)
                  AND (:since IS NULL OR (CASE WHEN d.document_type = 'chat'
                       THEN c.updated_at ELSE m.created_at END) >= :since)
                ORDER BY distance, d.chat_id, d.id
            """), {"embedding": sqlite_vec.serialize_float32(embedding), "agent_id": agent_id,
                   "current_chat_id": current_chat_id, "since": since}).mappings().all()
        return [dict(row) for row in rows if 1.0 - row["distance"] >= settings.semantic_search_min_similarity]

    def store(self, document, embedding):
        with self._session_factory.begin() as session:
            current = self._documents(session, document.chat_id)
            if document not in current:
                return
            old_id = session.scalar(text("""
                SELECT id FROM chat_embedding_documents
                WHERE chat_id = :chat_id AND document_type = :kind
                  AND agent_message_id IS :agent_id
            """), {"chat_id": document.chat_id, "kind": document.kind, "agent_id": document.agent_message_id})
            if old_id is not None:
                session.execute(text("DELETE FROM chat_embedding_documents WHERE id = :id"), {"id": old_id})
            result = session.execute(text("""
                INSERT INTO chat_embedding_documents
                    (chat_id, document_type, agent_message_id, user_message_id, content_hash)
                VALUES (:chat_id, :kind, :agent_id, :user_id, :hash)
            """), {"chat_id": document.chat_id, "kind": document.kind,
                   "agent_id": document.agent_message_id, "user_id": document.user_message_id,
                   "hash": document.content_hash})
            session.execute(text("INSERT INTO chat_embeddings(rowid, embedding) VALUES (:id, :embedding)"),
                            {"id": result.lastrowid, "embedding": sqlite_vec.serialize_float32(embedding)})
