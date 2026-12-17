import argparse
import io

from docx import Document as DocxDocument
from fpdf import FPDF
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.chunk_model import Chunk
from app.models.document_model import Document
from app.models.user_model import User
from app.schemas.document_schemas import DocumentUploadMeta
from app.services import document_service
from app.services.ingestion_service import ingest_document
from scripts.seed_content import SEED_DOCUMENTS, SeedDoc


def _latin1(text: str) -> str:
    return text.encode("latin-1", "replace").decode("latin-1")  # core pdf fonts are Latin-1


def build_pdf(title: str, blocks: tuple) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def write(text: str, size: int, style: str, height: int) -> None:
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(0, height, _latin1(text), new_x="LMARGIN", new_y="NEXT")

    write(title, 16, "B", 10)
    pdf.ln(2)
    for block in blocks:
        if block[0] in ("h", "p") and not block[1].strip():
            continue

        kind = block[0]
        if kind == "h":
            pdf.ln(2)
            write(block[1], 12, "B", 8)
        elif kind == "p":
            write(block[1], 11, "", 6)
            pdf.ln(1)
        elif kind == "table":
            for row in block[1]:
                write(" | ".join(row), 11, "", 6)
            pdf.ln(1)
        elif kind == "page":
            pdf.add_page()
    return bytes(pdf.output())


def build_docx(title: str, blocks: tuple) -> bytes:
    document = DocxDocument()
    document.add_heading(title, level=1)
    for block in blocks:
        if block[0] in ("h", "p") and not block[1].strip():
            continue

        kind = block[0]
        if kind == "h":
            document.add_heading(block[1], level=2)
        elif kind == "p":
            document.add_paragraph(block[1])
        elif kind == "table":
            rows = block[1]
            table = document.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    table.cell(r, c).text = value
        elif kind == "page":
            document.add_page_break()
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()



def build_file(seed: SeedDoc) -> bytes:
    builder = build_pdf if seed.kind == "pdf" else build_docx
    return builder(seed.title, seed.blocks)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete the seeded documents first, then create them again",
    )
    args = parser.parse_args()

    settings = get_settings()
    target = make_url(settings.database_url.get_secret_value())
    print(f"Seeding documents in: {target.render_as_string(hide_password=True)}")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    titles = [seed.title for seed in SEED_DOCUMENTS]
    created_ids = []

    with SessionLocal() as db:
        if args.reset:
            db.execute(delete(Document).where(Document.title.in_(titles)))  # chunks cascade
            db.commit()

        users = {user.email: user for user in db.scalars(select(User))}
        existing = set(db.scalars(select(Document.title).where(Document.title.in_(titles))))

        for seed in SEED_DOCUMENTS:
            if seed.title in existing:
                continue
            uploader = users.get(seed.uploader_email)
            if uploader is None:
                raise SystemExit("Demo users are missing. Run: python -m scripts.seed_users")
            meta = DocumentUploadMeta(
                title=seed.title,
                category=seed.category,
                department=seed.department,
                extra_roles=list(seed.extra_roles),
            )
            document = document_service.create_document(
                db, uploader, meta, seed.filename, build_file(seed), max_bytes
            )
            created_ids.append(document.id)

    for document_id in created_ids:
        ingest_document(document_id)  # same pipeline as a real upload

    with SessionLocal() as db:
        rows = db.execute(
            select(Document.title, Document.category, Document.status, func.count(Chunk.id))
            .outerjoin(Chunk, Chunk.document_id == Document.id)
            .where(Document.title.in_(titles))
            .group_by(Document.id, Document.title, Document.category, Document.status)
            .order_by(Document.title)
        ).all()

    print(f"Created {len(created_ids)} new, {len(titles) - len(created_ids)} already existed.")
    for title, category, status, chunks in rows:
        print(f"  {title:28} {category:16} {status:8} chunks={chunks}")


if __name__ == "__main__":
    main()