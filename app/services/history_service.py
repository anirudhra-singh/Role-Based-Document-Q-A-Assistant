import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat_model import ChatSession, ChatTurn
from app.models.chunk_model import Chunk
from app.models.document_model import Document
from app.models.user_model import User
from app.services.access_service import retrievable_clause

MAX_TURNS_PER_SESSION = 50
HISTORY_TURNS_IN_PROMPT = 3
TITLE_CHARS = 80


def get_owned_session(db: Session, user: User, session_id: uuid.UUID) -> ChatSession | None:
    return db.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id)
    )


def count_turns(db: Session, session_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count(ChatTurn.id)).where(ChatTurn.session_id == session_id)) or 0
    )


def list_sessions(db: Session, user: User, limit: int, offset: int) -> list[ChatSession]:
    stmt = (
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def _still_readable(db: Session, user: User, turns: list[ChatTurn]) -> list[ChatTurn]:
    wanted = {chunk_id for turn in turns for chunk_id in turn.chunk_ids}
    if not wanted:
        return turns
    readable = set(
        db.scalars(
            select(Chunk.id)
            .join(Document, Document.id == Chunk.document_id)
            .where(Chunk.id.in_(wanted), retrievable_clause(user))
        )
    )
    return [turn for turn in turns if set(turn.chunk_ids) <= readable]


def recent_visible_turns(
    db: Session, user: User, session_id: uuid.UUID, scan: int = 10
) -> list[ChatTurn]:
    newest_first = list(
        db.scalars(
            select(ChatTurn)
            .where(ChatTurn.session_id == session_id)
            .order_by(ChatTurn.created_at.desc(), ChatTurn.id.desc())
            .limit(scan)
        )
    )
    return _still_readable(db, user, list(reversed(newest_first)))


def save_turn(
    db: Session,
    user: User,
    session: ChatSession | None,
    question: str,
    answer_text: str,
    answered: bool,
    chunk_ids: list[uuid.UUID],
    citations: list[dict],
) -> ChatSession:
    if session is None:
        session = ChatSession(user_id=user.id, title=question[:TITLE_CHARS])
        db.add(session)
        db.flush()
    db.add(
        ChatTurn(
            session_id=session.id,
            question=question,
            answer=answer_text,
            answered=answered,
            chunk_ids=chunk_ids,
            citations=citations,
        )
    )
    session.updated_at = func.now()
    db.commit()
    return session


def delete_session(db: Session, user: User, session_id: uuid.UUID) -> bool:
    session = get_owned_session(db, user, session_id)
    if session is None:
        return False
    db.delete(session)  
    db.commit()
    return True

def get_visible_turn(db: Session, user: User, turn_id: uuid.UUID) -> ChatTurn | None:
    turn = db.scalar(
        select(ChatTurn)
        .join(ChatSession, ChatSession.id == ChatTurn.session_id)
        .where(ChatTurn.id == turn_id, ChatSession.user_id == user.id)
    )
    if turn is None:
        return None
    return turn if _still_readable(db, user, [turn]) else None