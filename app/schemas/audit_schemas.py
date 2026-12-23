import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.audit_log_model import AuditLog


class AuditLogOut(BaseModel):
    """One question, as an admin may see it: numbers and flags, never text or chunk IDs."""

    id: uuid.UUID
    user_id: uuid.UUID | None
    session_id: uuid.UUID | None
    answered: bool
    error_code: str | None
    chunk_count: int
    latency_ms: int
    tokens_in: int
    tokens_out: int
    cost_usd: float
    created_at: datetime

    @classmethod
    def from_row(cls, row: AuditLog) -> "AuditLogOut":
        return cls(
            id=row.id,
            user_id=row.user_id,
            session_id=row.session_id,
            answered=row.answered,
            error_code=row.error_code,
            chunk_count=len(row.chunk_ids_used),
            latency_ms=row.latency_ms,
            tokens_in=row.tokens_in,
            tokens_out=row.tokens_out,
            cost_usd=float(row.cost_usd),
            created_at=row.created_at,
        )


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    target_id: uuid.UUID | None
    details: dict | None
    created_at: datetime