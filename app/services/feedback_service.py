import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.feedback_model import Feedback
from app.models.user_model import User
from app.services import history_service


def save_feedback(
    db: Session, user: User, turn_id: uuid.UUID, rating: int, comment: str | None
) -> Feedback | None:
    """Create or replace the user's rating for one answer. None = no such answer for this user."""
    turn = history_service.get_visible_turn(db, user, turn_id)
    if turn is None:
        return None

    stmt = insert(Feedback).values(
        turn_id=turn.id, user_id=user.id, rating=rating, comment=comment
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["turn_id"],  # one rating per answer: a second one replaces the first
        set_={"rating": rating, "comment": comment, "updated_at": func.now()},
    )
    db.execute(stmt)
    db.commit()
    return db.scalar(select(Feedback).where(Feedback.turn_id == turn.id))