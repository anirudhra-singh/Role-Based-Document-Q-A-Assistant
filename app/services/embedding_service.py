from sqlalchemy import or_, select, update

from app.db.session import SessionLocal
from app.integrations.embedder import get_embedder
from app.models.chunk_model import Chunk
from app.models.document_model import Document


def chunk_embedding_text(title: str, content: str) -> str:
    return f"{title}\n\n{content}"


def embed_chunks(batch_size: int = 50) -> int:
    embedder = get_embedder()
    total = 0
    while True:
        with SessionLocal() as db:
            rows = db.execute(
                select(Chunk.id, Chunk.content, Document.title)
                .join(Document, Document.id == Chunk.document_id)
                .where(
                    Document.status == "ready",
                    or_(
                        Chunk.embedding.is_(None),
                        Chunk.embedding_model.is_distinct_from(embedder.model_name),
                    ),
                )
                .order_by(Chunk.id)
                .limit(batch_size)
            ).all()
            if not rows:
                return total

            vectors = embedder.embed_documents(
                [chunk_embedding_text(row.title, row.content) for row in rows]
            )
            for row, vector in zip(rows, vectors):
                db.execute(
                    update(Chunk)
                    .where(Chunk.id == row.id)
                    .values(embedding=vector, embedding_model=embedder.model_name)
                )
            db.commit()
            total += len(rows)