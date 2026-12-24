import logging
import time
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.embedder import EmbeddingError
from app.integrations.llm import LLMError
from app.models.user_model import User
from app.services import audit_service, history_service
from app.services.answer_service import AnswerOutcome, HistoryTurn, answer_question
from app.agent.graph import run_agent

logger = logging.getLogger(__name__)


class DailyLimitExceededError(Exception):
    """the user, or the whole app, used up today's token budget."""



class AssistantUnavailableError(Exception):
    """the embedding or LLM service failed. Details are in the log and the audit row."""


class SessionNotFoundError(Exception):
    """No such chat for this user (or it belongs to somebody else)."""


class SessionFullError(Exception):
    """The chat reached its turn limit."""


@dataclass(frozen=True)
class AskResult:
    outcome: AnswerOutcome
    session_id: uuid.UUID


def ask(db: Session, user: User, question: str, session_id: uuid.UUID | None = None) -> AskResult:
    settings = get_settings()

    session = None
    history: list[HistoryTurn] = []
    if session_id is not None:
        session = history_service.get_owned_session(db, user, session_id)
        if session is None:
            raise SessionNotFoundError
        if history_service.count_turns(db, session.id) >= history_service.MAX_TURNS_PER_SESSION:
            raise SessionFullError
        visible = history_service.recent_visible_turns(db, user, session.id)
        history = [
            HistoryTurn(question=turn.question, answer=turn.answer)
            for turn in visible[-history_service.HISTORY_TURNS_IN_PROMPT :]
        ]

    
    if audit_service.tokens_used_today(db, user.id) >= settings.user_daily_token_limit:
        raise DailyLimitExceededError
    if audit_service.tokens_used_today(db) >= settings.global_daily_token_limit:
        raise DailyLimitExceededError

    started = time.perf_counter()
    try:
        if settings.agent_enabled:
            outcome = run_agent(db, user, question, history)
        else:
            outcome = answer_question(db, user, question, history)
    except (EmbeddingError, LLMError) as exc:
        code = str(exc.args[0] if exc.args else type(exc).__name__)[:50]
        logger.error("ask failed user=%s reason=%s", user.id, code)
        audit_service.record_ask(
            db,
            user_id=user.id,
            answered=False,
            chunk_ids=[],
            latency_ms=int((time.perf_counter() - started) * 1000),
            tokens_in=0,
            tokens_out=0,
            error_code=code,
            session_id=session.id if session else None,
        )
        raise AssistantUnavailableError from None

    saved = history_service.save_turn(
        db,
        user,
        session,
        question,
        answer_text=outcome.answer.answer,
        answered=outcome.answer.answered,
        chunk_ids=outcome.retrieved_chunk_ids,
        citations=[citation.model_dump(mode="json") for citation in outcome.answer.citations],
    )
    audit_service.record_ask(
        db,
        user_id=user.id,
        answered=outcome.answer.answered,
        chunk_ids=outcome.retrieved_chunk_ids,
        latency_ms=outcome.latency_ms,
        tokens_in=outcome.tokens_in,
        tokens_out=outcome.tokens_out,
        session_id=saved.id,
    )
    return AskResult(outcome=outcome, session_id=saved.id)