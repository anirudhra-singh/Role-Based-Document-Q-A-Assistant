import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.integrations.embedder import EmbeddingError, get_embedder
from app.models.user_model import User
from app.services.retrieval_service import hybrid_search, keyword_search, vector_search


def main() -> None:
    parser = argparse.ArgumentParser(description="Search as a given user (developer tool).")
    parser.add_argument("--user", required=True, help="email of the user to search as")
    parser.add_argument("--mode", choices=["keyword", "vector", "hybrid"], default="hybrid")
    parser.add_argument("query")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.user.strip().lower()))
        if user is None:
            raise SystemExit("No such user.")

        if args.mode != "keyword":
            print("(the question text is sent to the Gemini API to be embedded)")
        try:
            if args.mode == "keyword":
                results = keyword_search(db, user, args.query)
            elif args.mode == "vector":
                embedder = get_embedder()
                vector = embedder.embed_query(args.query)
                results = vector_search(db, user, vector, embedder.model_name)
            else:
                results = hybrid_search(db, user, args.query)
        except EmbeddingError as exc:
            raise SystemExit(f"Embedding failed: {exc.args[0] if exc.args else 'unknown'}")

    print(f"{user.full_name} ({user.role}, {user.department}) [{args.mode}]: {len(results)} result(s)")
    for result in results:
        page = result.page_number if result.page_number is not None else "-"
        similarity = f"{result.similarity:.3f}" if result.similarity is not None else "-"
        snippet = " ".join(result.content.split())[:80]
        print(
            f"  score={result.score:.4f} sim={similarity}  "
            f"{result.document_title} (page {page}): {snippet}..."
        )


if __name__ == "__main__":
    main()