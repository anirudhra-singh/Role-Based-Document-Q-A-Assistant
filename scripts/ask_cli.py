import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.integrations.embedder import EmbeddingError
from app.integrations.llm import LLMError
from app.models.user_model import User
from app.services.answer_service import answer_question
from app.agent.graph import run_agent
from app.core.config import get_settings

def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question as a given user (developer tool).")
    parser.add_argument("--user", required=True, help="email of the user to ask as")
    parser.add_argument("question")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.user.strip().lower()))
        if user is None:
            raise SystemExit("No such user.")
        print("(the question and the retrieved chunks are sent to the Gemini API)")
        try:
            runner = run_agent if get_settings().agent_enabled else answer_question
            outcome = runner(db, user, args.question)
        except (EmbeddingError, LLMError) as exc:
            raise SystemExit(f"Failed: {exc.args[0] if exc.args else 'unknown'}")

    result = outcome.answer
    print(f"\n{user.full_name} ({user.role}, {user.department}) asked.")
    print(f"answered = {result.answered}")
    print(result.answer)
    if result.proposal:
        print(f"  [draft ticket] {result.proposal.title}  (id {result.proposal.action_id}, nothing created yet)")
    for citation in result.citations:
        page = citation.page_number if citation.page_number is not None else "-"
        print(f"  [{citation.document_title}, page {page}]")
    print(
        f"\nchunks sent to model: {len(outcome.retrieved_chunk_ids)} | "
        f"tokens in/out: {outcome.tokens_in}/{outcome.tokens_out} | "
        f"latency: {outcome.latency_ms} ms"
    )


if __name__ == "__main__":
    main()