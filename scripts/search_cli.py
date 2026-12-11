import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.user_model import User
from app.services.retrieval_service import keyword_search


def main() -> None:
    parser = argparse.ArgumentParser(description="Keyword search as a given user (developer tool).")
    parser.add_argument("--user", required=True, help="email of the user to search as")
    parser.add_argument("query")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.user.strip().lower()))
        if user is None:
            raise SystemExit("No such user.")
        results = keyword_search(db, user, args.query)

    print(f"{user.full_name} ({user.role}, {user.department}) searched: {len(results)} result(s)")
    for result in results:
        page = result.page_number if result.page_number is not None else "-"
        snippet = " ".join(result.content.split())[:90]
        print(f"  {result.score:.3f}  {result.document_title} (page {page}): {snippet}...")


if __name__ == "__main__":
    main()