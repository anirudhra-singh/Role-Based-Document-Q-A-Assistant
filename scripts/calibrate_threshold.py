from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.embedder import get_embedder
from app.models.user_model import User
from app.services.retrieval_service import vector_search
from evals.questions import QUESTIONS


def main() -> None:
    embedder = get_embedder()
    results = []
    with SessionLocal() as db:
        users = {user.email: user for user in db.scalars(select(User))}
        for question in QUESTIONS:
            vector = embedder.embed_query(question.question)
            hits = vector_search(db, users[question.user_email], vector, embedder.model_name, limit=1)
            best = hits[0].similarity if hits else 0.0
            results.append((question, best))

    print("best vector similarity per question (highest first):\n")
    for question, best in sorted(results, key=lambda item: -item[1]):
        label = "ANSWER " if question.should_answer else "REFUSE "
        print(f"  {best:.3f}  {label} {question.id}  {question.question[:60]}")

    answer_min = min(best for q, best in results if q.should_answer)
    refuse_max = max(best for q, best in results if not q.should_answer)
    print(f"\nlowest similarity among ANSWER questions : {answer_min:.3f}")
    print(f"highest similarity among REFUSE questions: {refuse_max:.3f}")
    if answer_min > refuse_max:
        print(f"They separate. A threshold near {(answer_min + refuse_max) / 2:.2f} fits these questions.")
    else:
        print(f"current ANSWER_MIN_SIMILARITY = {get_settings().answer_min_similarity}")


if __name__ == "__main__":
    main()