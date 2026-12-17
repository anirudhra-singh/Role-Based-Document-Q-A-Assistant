from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import ASK_LIMIT, limiter, user_or_ip_key
from app.dependencies import get_current_user, get_db
from app.models.user_model import User
from app.schemas.answer_schemas import Answer
from app.schemas.chat_schemas import AskRequest
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/ask", response_model=Answer)
@limiter.limit(ASK_LIMIT, key_func=user_or_ip_key)
def ask(
    request: Request,
    body: AskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Answer:
    try:
        outcome = chat_service.ask(db, user, body.question)
    except chat_service.DailyLimitExceededError:
        raise HTTPException(status_code=429, detail="Daily usage limit reached. Try again tomorrow.")
    except chat_service.AssistantUnavailableError:
        raise HTTPException(
            status_code=503, detail="The assistant is temporarily unavailable. Please try again."
        )
    return outcome.answer