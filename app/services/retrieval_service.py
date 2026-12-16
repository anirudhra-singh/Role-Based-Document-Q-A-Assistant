import uuid
from dataclasses import dataclass, replace

from sqlalchemy import Text, cast, func, literal_column, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.embedder import get_embedder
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
    score: float  # meaning depends on the search ts_rank, cosine similarity, or RRF score
    similarity: float | None = None  


def _clean_query(query: str) -> str:
    return query.strip()[:MAX_QUERY_CHARS]


def _clamp(limit: int) -> int:
    return max(1, min(limit, MAX_RESULTS))


def _or_tsquery(query: str):
    """plainto_tsquery ANDs every word and never raises syntax errors on user input.
    A natural-language question has incidental words, so we turn the ANDs into ORs and let
    ts_rank put the chunks that match the most words first."""
    parsed = func.plainto_tsquery(literal_column(f"'{FTS_CONFIG}'"), query, type_=TSQUERY)
    return cast(func.replace(cast(parsed, Text), " & ", " | "), TSQUERY)


def keyword_search(db: Session, user: User, query: str, limit: int = 10) -> list[RetrievedChunk]:
    query = _clean_query(query)
    if not query:
        return []
    limit = _clamp(limit)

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
            retrievable_clause(user),  # permission filter inside the same query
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


def vector_search(
    db: Session,
    user: User,
    query_vector: list[float],
    model_name: str,
    limit: int = 10,
) -> list[RetrievedChunk]:
    """Nearest chunks by cosine distance, from documents this user may read.

    No vector index yet: an exact scan is right for a small corpus. When we add HNSW,
    the ORDER BY must be the distance alone, and filtered searches need iterative scans.
    """
    limit = _clamp(limit)
    distance = Chunk.embedding.cosine_distance(query_vector).label("distance")

    stmt = (
        select(
            Chunk.id,
            Chunk.document_id,
            Document.title,
            Chunk.page_number,
            Chunk.content,
            distance,
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(
            retrievable_clause(user),  
            Chunk.embedding.is_not(None),
            Chunk.embedding_model == model_name,  
        )
        .order_by(distance, Chunk.id)
        .limit(limit)
    )

    hits = []
    for row in db.execute(stmt).all():
        similarity = 1.0 - float(row.distance)
        hits.append(
            RetrievedChunk(
                chunk_id=row.id,
                document_id=row.document_id,
                document_title=row.title,
                page_number=row.page_number,
                content=row.content,
                score=similarity,
                similarity=similarity,
            )
        )
    return hits


def reciprocal_rank_fusion(
    rankings: list[list[RetrievedChunk]], k: int = 60, limit: int = 10
) -> list[RetrievedChunk]:
    """Merge ranked lists. Each list gives a chunk 1 / (k + rank), and the scores add up.

    Pure function: no database, no API. It only reorders chunks it was given, so it
    cannot introduce a chunk the permission filter did not already allow.
    """
    scores: dict[uuid.UUID, float] = {}
    first_seen: dict[uuid.UUID, RetrievedChunk] = {}
    similarity: dict[uuid.UUID, float] = {}

    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            first_seen.setdefault(hit.chunk_id, hit)
            if hit.similarity is not None:
                similarity[hit.chunk_id] = hit.similarity

    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], str(chunk_id)))
    return [
        replace(
            first_seen[chunk_id],
            score=scores[chunk_id],
            similarity=similarity.get(chunk_id),
        )
        for chunk_id in ordered[:limit]
    ]


def hybrid_search(
    db: Session,
    user: User,
    query: str,
    limit: int | None = None,
    candidates: int | None = None,
) -> list[RetrievedChunk]:
    """Keyword + vector search, both permission-filtered, merged with RRF.

    Raises EmbeddingError if the question cannot be embedded.
    """
    settings = get_settings()
    limit = settings.retrieval_top_k if limit is None else limit
    candidates = settings.retrieval_candidates if candidates is None else candidates

    query = _clean_query(query)
    if not query:
        return []

    embedder = get_embedder()
    query_vector = embedder.embed_query(query)  

    keyword_hits = keyword_search(db, user, query, limit=candidates)
    vector_hits = vector_search(db, user, query_vector, embedder.model_name, limit=candidates)
    return reciprocal_rank_fusion(
        [keyword_hits, vector_hits], k=settings.rrf_k, limit=_clamp(limit)
    )