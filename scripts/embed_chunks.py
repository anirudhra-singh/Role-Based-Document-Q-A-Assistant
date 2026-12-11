import argparse

from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.services.embedding_service import embed_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Embed chunks that have no vector yet.")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation question")
    args = parser.parse_args()

    settings = get_settings()
    target = make_url(settings.database_url.get_secret_value())
    print(f"Embedding chunks in: {target.render_as_string(hide_password=True)}")
    print(f"Model: {settings.embedding_model} ({settings.embedding_dimensions} dimensions)")

    if not args.yes:
        answer = input(
        )
        if answer.strip().lower() != "y":
            raise SystemExit("Cancelled.")

    count = embed_chunks(batch_size=settings.embedding_batch_size)
    print(f"Embedded {count} chunk(s).")


if __name__ == "__main__":
    main()