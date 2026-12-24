import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.rate_limit import ACTION_LIMIT, limiter, user_or_ip_key
from app.dependencies import get_current_user, get_db
from app.models.ticket_model import Ticket
from app.models.user_model import User
from app.schemas.ticket_schemas import TicketOut
from app.services import action_service

router = APIRouter(tags=["tickets"])

NOT_FOUND = "This request was not found or has expired."


@router.post("/actions/{action_id}/confirm", response_model=TicketOut, status_code=201)
@limiter.limit(ACTION_LIMIT, key_func=user_or_ip_key)
def confirm_action(
    request: Request,
    action_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    try:
        ticket = action_service.confirm_ticket_action(db, user, action_id)
    except action_service.TicketLimitError:
        raise HTTPException(status_code=429, detail="Daily ticket limit reached. Try again tomorrow.")
    if ticket is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return ticket


@router.post("/actions/{action_id}/cancel", status_code=204)
@limiter.limit(ACTION_LIMIT, key_func=user_or_ip_key)
def cancel_action(
    request: Request,
    action_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    if not action_service.cancel_action(db, user, action_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return Response(status_code=204)


@router.get("/tickets", response_model=list[TicketOut])
def my_tickets(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Ticket]:
    return action_service.list_my_tickets(db, user, limit, offset)