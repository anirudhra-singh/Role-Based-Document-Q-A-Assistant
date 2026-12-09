import logging
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, undefer

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.chunk_model import Chunk
from app.models.document_model import Document
from app.services.chunking_service import split_pages
from app.services.parsing_service import IngestionError, extract_pages

logger = logging.getLogger(__name__)


def _mark_failed(db: Session, document_id: uuid.UUID, exc: Exception) -> None:
    reason = exc.args[0] if isinstance(exc, IngestionError) and exc.args else type(exc).__name__
    logger.error("ingestion failed document=%s reason=%s", document_id, reason)
    db.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(status="failed", failure_reason=str(reason)[:50])
    )
    db.commit()

#  parse, chunk and store one document. runs in the background with its own session
def ingest_document(document_id: uuid.UUID) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        document = db.scalar(
            select(Document)
            .options(undefer(Document.file_data))
            .where(Document.id == document_id, Document.status == "pending")
            .with_for_update(skip_locked=True)
        )
        if document is None:
            return  # unknown, already processed, or another worker has it

        try:
            pages = extract_pages(document.original_filename, document.file_data)
            drafts = split_pages(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
            if not drafts:
                raise IngestionError("no_chunks")

            db.execute(delete(Chunk).where(Chunk.document_id == document.id))  
            db.add_all(
                Chunk(
                    document_id=document.id,
                    chunk_index=index,
                    page_number=draft.page_number,
                    content=draft.content,
                )
                for index, draft in enumerate(drafts)
            )
            document.status = "ready"
            db.commit()  # chunks and status change together, or not at all
            logger.info("ingested document=%s chunks=%d", document_id, len(drafts))
        except Exception as exc:
            db.rollback()
            _mark_failed(db, document_id, exc)

# process every pending document used to recover after a restart
def ingest_all_pending() -> int:
    with SessionLocal() as db:
        ids = list(
            db.scalars(
                select(Document.id)
                .where(Document.status == "pending")
                .order_by(Document.created_at)
            )
        )
    for document_id in ids:
        ingest_document(document_id)
    return len(ids)