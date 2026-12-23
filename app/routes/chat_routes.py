import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.rate_limit import ASK_LIMIT, FEEDBACK_LIMIT, limiter, user_or_ip_key
from app.dependencies import get_current_user, get_db
from app.models.chat_model import ChatSession, ChatTurn
from app.models.feedback_model import Feedback
from app.models.user_model import User
from app.schemas.chat_schemas import (
    AskRequest,
    AskResponse,
    FeedbackOut,
    FeedbackRequest,
    SessionOut,
    TurnOut,
)
from app.services import chat_service, feedback_service, history_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/ask", response_model=AskResponse)
@limiter.limit(ASK_LIMIT, key_func=user_or_ip_key)
def ask(
    request: Request,
    body: AskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AskResponse:
    try:
        result = chat_service.ask(db, user, body.question, body.session_id)
    except chat_service.SessionNotFoundError:
        raise HTTPException(status_code=404, detail="Chat not found")
    except chat_service.SessionFullError:
        raise HTTPException(status_code=409, detail="This chat is full. Please start a new one.")
    except chat_service.DailyLimitExceededError:
        raise HTTPException(status_code=429, detail="Daily usage limit reached. Try again tomorrow.")
    except chat_service.AssistantUnavailableError:
        raise HTTPException(
            status_code=503, detail="The assistant is temporarily unavailable. Please try again."
        )
    return AskResponse(**result.outcome.answer.model_dump(), session_id=result.session_id)


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ChatSession]:
    return history_service.list_sessions(db, user, limit, offset)


@router.get("/sessions/{session_id}/turns", response_model=list[TurnOut])
def session_turns(
    session_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ChatTurn]:
    session = history_service.get_owned_session(db, user, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return history_service.recent_visible_turns(db, user, session.id, scan=limit)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    if not history_service.delete_session(db, user, session_id):
        raise HTTPException(status_code=404, detail="Chat not found")
    return Response(status_code=204)

@router.post("/feedback", response_model=FeedbackOut)
@limiter.limit(FEEDBACK_LIMIT, key_func=user_or_ip_key)
def give_feedback(
    request: Request,
    body: FeedbackRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Feedback:
    feedback = feedback_service.save_feedback(db, user, body.turn_id, body.rating, body.comment)
    if feedback is None:
        raise HTTPException(status_code=404, detail="Answer not found")
    return feedback