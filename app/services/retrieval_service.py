import uuid
from dataclasses import dataclass

from sqlalchemy import Text, cast, func, literal_column, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from app.models.chunk_model import FTS_CONFIG, Chunk
from app.models.document_model import Document
from app.models.user_model import User
from app.services.access_service import retrievable_clause

MAX_QUERY_CHARS = 300
MAX_RESULTS = 50


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page_number: int | None
    content: str
    score: float


def _or_tsquery(query: str):
    parsed = func.plainto_tsquery(literal_column(f"'{FTS_CONFIG}'"), query, type_=TSQUERY)
    return cast(func.replace(cast(parsed, Text), " & ", " | "), TSQUERY)


def keyword_search(db: Session, user: User, query: str, limit: int = 10) -> list[RetrievedChunk]:
    query = query.strip()[:MAX_QUERY_CHARS]
    if not query:
        return []
    limit = max(1, min(limit, MAX_RESULTS))

    tsquery = _or_tsquery(query)
    score = func.ts_rank(Chunk.tsv, tsquery).label("score")

    stmt = (
        select(
            Chunk.id,
            Chunk.document_id,
            Document.title,
            Chunk.page_number,
            Chunk.content,
            score,
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(
            retrievable_clause(user),  # the permission filter inside the same query
            Chunk.tsv.op("@@", is_comparison=True)(tsquery),
        )
        .order_by(score.desc(), Chunk.id)
        .limit(limit)
    )

    return [
        RetrievedChunk(
            chunk_id=row.id,
            document_id=row.document_id,
            document_title=row.title,
            page_number=row.page_number,
            content=row.content,
            score=float(row.score),
        )
        for row in db.execute(stmt).all()
    ]