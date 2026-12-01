"""Everything that reads or writes our Postgres tables.

Turns and their events are only ever inserted (append-only audit log);
conversations get their `updated_at` bumped so the sidebar can sort them.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Conversation, Feedback, Turn, TurnEvent, utcnow

STORED_TITLE_CHARS = 80  # the question stands in as the title until a turn is answered


class AuditRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def ensure_conversation(self, conversation_id: uuid.UUID | None, first_question: str) -> uuid.UUID:
        """The conversation to add a turn to: the given one if it exists, else
        a new one titled after its first question."""
        with self._sessions.begin() as session:
            if conversation_id is not None and session.get(Conversation, conversation_id) is not None:
                return conversation_id
            conversation = Conversation(id=conversation_id or uuid.uuid4(), title=first_question[:STORED_TITLE_CHARS])
            session.add(conversation)
            return conversation.id

    def record_turn(self, turn: Turn, events: Sequence[TurnEvent], title: str | None = None) -> None:
        """`title` (the chat title of an answered turn) renames a conversation still called
        after its first question: the first answered turn names it, later ones don't."""
        with self._sessions.begin() as session:
            session.add(turn)
            session.flush()  # the turn row must exist before its events reference it
            session.add_all(events)
            conversation = session.get(Conversation, turn.conversation_id)
            if conversation is not None:
                conversation.updated_at = utcnow()
                first_question = session.scalar(
                    select(Turn.question).where(Turn.conversation_id == conversation.id).order_by(Turn.created_at)
                )
                if title and conversation.title == (first_question or "")[:STORED_TITLE_CHARS]:
                    conversation.title = title[:STORED_TITLE_CHARS]

    def list_conversations(self, limit: int = 50, ids: Sequence[uuid.UUID] | None = None) -> list[Conversation]:
        """Most recent first; `ids` keeps only those conversations (one visitor's)."""
        with self._sessions() as session:
            query = select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit)
            if ids is not None:
                query = query.where(Conversation.id.in_(ids))
            return list(session.scalars(query))

    def count_turns_since(self, since: datetime) -> int:
        with self._sessions() as session:
            return session.scalar(select(func.count()).select_from(Turn).where(Turn.created_at >= since)) or 0

    def conversation_turns(self, conversation_id: uuid.UUID) -> list[Turn]:
        with self._sessions() as session:
            query = select(Turn).where(Turn.conversation_id == conversation_id).order_by(Turn.created_at)
            return list(session.scalars(query))

    def turn_events(self, turn_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[TurnEvent]]:
        """The steps of several turns in one query, each turn's in order."""
        events: dict[uuid.UUID, list[TurnEvent]] = {turn_id: [] for turn_id in turn_ids}
        with self._sessions() as session:
            query = select(TurnEvent).where(TurnEvent.turn_id.in_(turn_ids)).order_by(TurnEvent.turn_id, TurnEvent.seq)
            for event in session.scalars(query):
                events[event.turn_id].append(event)
        return events

    def add_feedback(self, turn_id: uuid.UUID, rating: int, comment: str | None) -> bool:
        """False if the turn doesn't exist."""
        with self._sessions.begin() as session:
            if session.get(Turn, turn_id) is None:
                return False
            session.add(Feedback(turn_id=turn_id, rating=rating, comment=comment))
            return True
