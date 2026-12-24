import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.agent.tools import make_ticket_tool
from app.core.config import get_settings
from app.core.constants import ACTION_KIND_IT_TICKET
from app.models.pending_action_model import PendingAction
from app.models.ticket_model import Ticket
from app.models.user_model import User
from app.services import audit_service

TITLE_MAX = 120
DESCRIPTION_MAX = 1000


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class TicketLimitError(Exception):
    """user already created today maximum number of tickets"""


def clean_text(value: str, limit: int) -> str:
    return _CONTROL_CHARS.sub("", value).strip()[:limit]


def _utc_day_start() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def create_pending_ticket(db: Session, user: User, title: str, description: str) -> PendingAction:
    title = clean_text(title, TITLE_MAX)
    description = clean_text(description, DESCRIPTION_MAX) or title
    if not title:
        raise ValueError("empty ticket title")

    now = datetime.now(timezone.utc)
    db.execute(
        update(PendingAction)
        .where(PendingAction.user_id == user.id, PendingAction.status == "pending")
        .values(status="cancelled", resolved_at=now)
    )
    action = PendingAction(
        user_id=user.id,
        kind=ACTION_KIND_IT_TICKET,
        payload={"title": title, "description": description},
        expires_at=now + timedelta(minutes=get_settings().action_ttl_minutes),
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


def confirm_ticket_action(db: Session, user: User, action_id: uuid.UUID) -> Ticket | None:
    now = datetime.now(timezone.utc)
    action = db.scalar(
        select(PendingAction)
        .where(
            PendingAction.id == action_id,
            PendingAction.user_id == user.id, 
            PendingAction.kind == ACTION_KIND_IT_TICKET,
        )
        .with_for_update()  # two simultaneous confirms: the second waits, then sees "confirmed"
    )
    if action is None or action.status != "pending" or action.expires_at <= now:
        return None

    created_today = db.scalar(
        select(func.count(Ticket.id)).where(
            Ticket.user_id == user.id, Ticket.created_at >= _utc_day_start()
        )
    )
    if (created_today or 0) >= get_settings().ticket_daily_limit:
        raise TicketLimitError

  
    ticket = make_ticket_tool(db, user).invoke(
        {"title": action.payload["title"], "description": action.payload["description"]}
    )
    ticket.action_id = action.id
    action.status = "confirmed"
    action.resolved_at = now
    audit_service.add_event(db, actor_id=user.id, action="ticket.create", target_id=ticket.id)
    db.commit()
    db.refresh(ticket)
    return ticket


def cancel_action(db: Session, user: User, action_id: uuid.UUID) -> bool:
    result = db.execute(
        update(PendingAction)
        .where(
            PendingAction.id == action_id,
            PendingAction.user_id == user.id,
            PendingAction.status == "pending",
        )
        .values(status="cancelled", resolved_at=datetime.now(timezone.utc))
    )
    db.commit()
    return result.rowcount == 1


def list_my_tickets(db: Session, user: User, limit: int, offset: int) -> list[Ticket]:
    stmt = (
        select(Ticket)
        .where(Ticket.user_id == user.id)
        .order_by(Ticket.created_at.desc(), Ticket.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))