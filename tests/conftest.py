import logging
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]

# throwaway pgvector postgres, started before any app module is imported
try:
    from testcontainers.postgres import PostgresContainer
except ImportError:  
    from testcontainers.community.postgres import PostgresContainer

_postgres = PostgresContainer(
    "pgvector/pgvector:pg17", username="test", password="test", dbname="test", driver="psycopg"
)
try:
    _postgres.start()
except Exception as exc:  
    pytest.exit(
        f"Could not start the test database container ({type(exc).__name__}). "
        "Is Docker Desktop running? On Windows you can also try: "
        '$env:TESTCONTAINERS_RYUK_DISABLED="true"',
        returncode=2,
    )

TEST_DATABASE_URL = _postgres.get_connection_url()


os.environ.update(
    {
        "DATABASE_URL": TEST_DATABASE_URL,
        "SECRET_KEY": "test-secret-key-" + "x" * 40,
        "GEMINI_API_KEY": "test-key-not-real",  
        "ENVIRONMENT": "development",
        "DEBUG": "false",
        "RATE_LIMIT_ENABLED": "false",
        "AGENT_ENABLED": "true",
        "ANSWER_MIN_SIMILARITY": "0.05",
        "RETRIEVAL_TOP_K": "5",
        "RETRIEVAL_CANDIDATES": "20",
        "RRF_K": "60",
        "CHUNK_SIZE_CHARS": "2000",
        "CHUNK_OVERLAP_CHARS": "300",
        "USER_DAILY_TOKEN_LIMIT": "10000000",
        "GLOBAL_DAILY_TOKEN_LIMIT": "100000000",
        "MAX_UPLOAD_MB": "5",
    }
)


from sqlalchemy import text  
from sqlalchemy.engine import make_url  

from tests.fakes import FakeEmbedder, FakeLLM  # noqa: E402
from tests.helpers import Corpus, seed_documents, seed_users  # noqa: E402

EMBEDDER_USERS = [
    "app.services.retrieval_service",
    "app.services.ingestion_service",
    "app.services.embedding_service",
]
LLM_USERS = ["app.services.answer_service", "app.agent.graph"]


def pytest_sessionfinish(session, exitstatus):
    _postgres.stop()


def reset_db() -> None:
    """Empty every table. Refuses to run unless the engine points at the test container."""
    import app.models  # noqa: F401  (registers every table)
    from app.db.session import Base, engine

    assert engine.url == make_url(TEST_DATABASE_URL), (
        "refusing to wipe a database that is not the test container"
    )
    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


def build_corpus() -> Corpus:
    from app.db.session import SessionLocal

    reset_db()
    with SessionLocal() as session:
        users = seed_users(session)
        doc_ids = seed_documents(session, users)
        return Corpus(user_ids={name: user.id for name, user in users.items()}, doc_ids=doc_ids)


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    from alembic import command
    from alembic.config import Config

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(config, "head")  
    for logger in logging.root.manager.loggerDict.values():
        if isinstance(logger, logging.Logger):
            logger.disabled = False


@pytest.fixture(scope="session", autouse=True)
def fakes():
    embedder, llm = FakeEmbedder(), FakeLLM()
    with pytest.MonkeyPatch.context() as patcher:
        for module in EMBEDDER_USERS:
            patcher.setattr(f"{module}.get_embedder", lambda: embedder)
        for module in LLM_USERS:
            patcher.setattr(f"{module}.get_llm", lambda: llm)
        yield SimpleNamespace(embedder=embedder, llm=llm)


@pytest.fixture(autouse=True)
def _fresh_fakes(fakes):
    fakes.embedder.reset()
    fakes.llm.reset()


# every test starts with empty tables, except tests that share the read-only corpus
@pytest.fixture(autouse=True)
def _isolate(request, migrated_database):
    if "corpus" not in request.fixturenames:
        reset_db()
    yield

# users and the 8 documents, seeded once per test module. Tests using it must only read
@pytest.fixture(scope="module")
def corpus(migrated_database, fakes) -> Corpus:
    return build_corpus()


@pytest.fixture
def seeded(migrated_database, fakes) -> Corpus:
    return build_corpus()


@pytest.fixture
def db():
    from app.db.session import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client