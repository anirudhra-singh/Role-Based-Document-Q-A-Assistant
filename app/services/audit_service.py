import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.audit_event_model import AuditEvent
from app.models.audit_log_model import AuditLog

_MILLION = Decimal(1_000_000)


def _cost_usd(tokens_in: int, tokens_out: int) -> Decimal:
    settings = get_settings()
    price_in = Decimal(str(settings.llm_cost_per_million_input_usd))
    price_out = Decimal(str(settings.llm_cost_per_million_output_usd))
    cost = (Decimal(tokens_in) * price_in + Decimal(tokens_out) * price_out) / _MILLION
    return cost.quantize(Decimal("0.000001"))


def _utc_day_start() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def tokens_used_today(db: Session, user_id: uuid.UUID | None = None) -> int:
    """Tokens spent since 00:00 UTC. With a user_id: that user only. Without: the whole app."""
    stmt = select(func.coalesce(func.sum(AuditLog.tokens_in + AuditLog.tokens_out), 0)).where(
        AuditLog.created_at >= _utc_day_start()
    )
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    return int(db.scalar(stmt) or 0)


def record_ask(
    db: Session,
    *,
    user_id: uuid.UUID,
    answered: bool,
    chunk_ids: list[uuid.UUID],
    latency_ms: int,
    tokens_in: int,
    tokens_out: int,
    error_code: str | None = None,
    session_id: uuid.UUID | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            session_id=session_id,
            chunk_ids_used=chunk_ids,
            answered=answered,
            error_code=error_code,
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=_cost_usd(tokens_in, tokens_out),
        )
    )
    db.commit()


def add_event(
    db: Session,
    *,
    actor_id: uuid.UUID,
    action: str,
    target_id: uuid.UUID | None = None,
    details: dict | None = None,
) -> None:
    """Adds an audit event to the CURRENT transaction. The caller commits, so the event and
    the action it records succeed or fail together. Never put titles, names or secrets in details."""
    db.add(AuditEvent(actor_user_id=actor_id, action=action, target_id=target_id, details=details))


def list_audit_logs(
    db: Session,
    limit: int,
    offset: int,
    user_id: uuid.UUID | None = None,
    answered: bool | None = None,
    errors_only: bool = False,
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if answered is not None:
        stmt = stmt.where(AuditLog.answered == answered)
    if errors_only:
        stmt = stmt.where(AuditLog.error_code.is_not(None))
    return list(db.scalars(stmt.limit(limit).offset(offset)))


def list_events(
    db: Session, limit: int, offset: int, action: str | None = None
) -> list[AuditEvent]:
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id)
    if action is not None:
        stmt = stmt.where(AuditEvent.action == action)
    return list(db.scalars(stmt.limit(limit).offset(offset)))