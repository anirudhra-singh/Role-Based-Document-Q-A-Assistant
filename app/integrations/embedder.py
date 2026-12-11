import logging
import math
import random
import time
from functools import lru_cache
from typing import Protocol

import httpx
from google import genai
from google.genai import errors, types

from app.core.config import get_settings
from app.models.chunk_model import EMBEDDING_DIMENSIONS

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
DOCUMENT_ATTEMPTS = 5  
QUERY_ATTEMPTS = 3  # person is waiting for the answer


class EmbeddingError(Exception):
    """Embedding failed. The message is a short reason code """


class Embedder(Protocol):
    model_name: str
    dimensions: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm else vector


class GeminiEmbedder:
    def __init__(self, api_key: str, model_name: str, dimensions: int, batch_size: int) -> None:
        self._client = genai.Client(api_key=api_key)  
        self.model_name = model_name
        self.dimensions = dimensions
        self._batch_size = max(1, batch_size)

    def _embed(self, texts: list[str], task_type: str, max_attempts: int) -> list[list[float]]:
        config = types.EmbedContentConfig(
            task_type=task_type, output_dimensionality=self.dimensions
        )
        for attempt in range(1, max_attempts + 1):
            try:
                result = self._client.models.embed_content(
                    model=self.model_name, contents=texts, config=config
                )
                vectors = [list(item.values) for item in (result.embeddings or [])]
                break
            except (errors.APIError, httpx.TransportError) as exc:
                status = getattr(exc, "code", None)
                retryable = isinstance(exc, httpx.TransportError) or status in RETRYABLE_STATUS
                if not retryable or attempt == max_attempts:
                    logger.error("embedding failed status=%s type=%s", status, type(exc).__name__)
                    raise EmbeddingError("embedding_request_failed") from None
                delay = min(30.0, 2.0 ** (attempt - 1)) * random.uniform(0.5, 1.0)
                logger.warning("embedding retry attempt=%d status=%s wait=%.1fs", attempt, status, delay)
                time.sleep(delay)

        if len(vectors) != len(texts) or any(len(v) != self.dimensions for v in vectors):
            raise EmbeddingError("embedding_shape_mismatch")
        return [_normalize(vector) for vector in vectors]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(self._embed(batch, "RETRIEVAL_DOCUMENT", DOCUMENT_ATTEMPTS))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY", QUERY_ATTEMPTS)[0]


@lru_cache
def get_embedder() -> Embedder:
    """The ONLY place that decides which embedding provider is used"""
    settings = get_settings()
    if settings.embedding_dimensions != EMBEDDING_DIMENSIONS:
        raise EmbeddingError("dimension_mismatch")  # the column would reject the vectors
    if settings.embedding_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
        if not key:
            raise EmbeddingError("gemini_api_key_missing")
        return GeminiEmbedder(
            api_key=key,
            model_name=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
            batch_size=settings.embedding_batch_size,
        )
    raise EmbeddingError("unknown_embedding_provider")