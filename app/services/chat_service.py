import logging
import time

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.embedder import EmbeddingError
from app.integrations.llm import LLMError
from app.models.user_model import User
from app.services import audit_service
from app.services.answer_service import AnswerOutcome, answer_question

logger = logging.getLogger(__name__)


class DailyLimitExceededError(Exception):
    """the user, or the whole app, used up today's token budget."""


class AssistantUnavailableError(Exception):
    """the embedding or llm service failed details are in the log and the audit row."""


def ask(db: Session, user: User, question: str) -> AnswerOutcome:
    settings = get_settings()


    if audit_service.tokens_used_today(db, user.id) >= settings.user_daily_token_limit:
        raise DailyLimitExceededError
    if audit_service.tokens_used_today(db) >= settings.global_daily_token_limit:
        raise DailyLimitExceededError

    started = time.perf_counter()
    try:
        outcome = answer_question(db, user, question)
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
        )
        raise AssistantUnavailableError from None

    audit_service.record_ask(
        db,
        user_id=user.id,
        answered=outcome.answer.answered,
        chunk_ids=outcome.retrieved_chunk_ids,
        latency_ms=outcome.latency_ms,
        tokens_in=outcome.tokens_in,
        tokens_out=outcome.tokens_out,
    )
    return outcome