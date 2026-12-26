import uuid

import pytest
from sqlalchemy import select

from app.models.document_model import Document
from app.models.user_model import User
from app.services.retrieval_service import hybrid_search, keyword_search, vector_search
from tests.helpers import ALL_TITLES, VISIBLE, auth_headers

USERS = list(VISIBLE)
BROAD_QUERY = (
    "leave salary approval engineering finance CEO bands rating on-call purchase password holiday"
)

# (user, a query that exactly matches a hidden chunk, text that must never come back)
LEAK_CASES = [
    ("ravi", "The CEO annual base salary is INR 3.2 crore", "3.2 crore"),
    ("ravi", "Purchases need the Finance Head and the CFO", "CFO"),
    ("neha", "Annual base salary bands by level L5 Engineering Manager 28 - 40", "28 - 40"),
    ("amit", "The CEO holds 400,000 stock options that vest over 4 years", "400,000"),
    ("priya", "The annual bonus target is 8 percent of base salary for levels L1 to L3", "8 percent of base salary"),
]


def load_user(db, corpus, name) -> User:
    return db.get(User, corpus.user_ids[name])


def test_all_seed_documents_are_ready(db, corpus):
    statuses = dict(db.execute(select(Document.title, Document.status)).all())
    assert statuses == {title: "ready" for title in ALL_TITLES}


@pytest.mark.parametrize("name", USERS)
def test_document_list_matches_the_matrix(client, corpus, name):
    response = client.get("/documents", params={"limit": 100}, headers=auth_headers(corpus.user_ids[name]))
    assert response.status_code == 200
    assert {item["title"] for item in response.json()} == VISIBLE[name]


@pytest.mark.parametrize("name", USERS)
def test_document_detail_matches_the_matrix(client, corpus, name):
    headers = auth_headers(corpus.user_ids[name])
    missing = client.get(f"/documents/{uuid.uuid4()}", headers=headers)
    assert missing.status_code == 404
    for title, document_id in corpus.doc_ids.items():
        response = client.get(f"/documents/{document_id}", headers=headers)
        if title in VISIBLE[name]:
            assert response.status_code == 200, f"{name} should be able to read {title}"
        else:
            assert response.status_code == 404, f"{name} must NOT be able to read {title}"
            assert response.json() == missing.json()  # restricted looks exactly like missing


@pytest.mark.parametrize("name", USERS)
def test_keyword_search_only_returns_readable_documents(db, corpus, name):
    hits = keyword_search(db, load_user(db, corpus, name), BROAD_QUERY, limit=50)
    assert hits
    assert {hit.document_title for hit in hits} <= VISIBLE[name]


@pytest.mark.parametrize("name", USERS)
def test_vector_search_returns_every_readable_document_and_nothing_else(db, corpus, fakes, name):
    vector = fakes.embedder.embed_query(BROAD_QUERY)
    hits = vector_search(db, load_user(db, corpus, name), vector, fakes.embedder.model_name, limit=50)
    assert {hit.document_title for hit in hits} == VISIBLE[name]


@pytest.mark.parametrize("name", USERS)
def test_hybrid_search_only_returns_readable_documents(db, corpus, name):
    hits = hybrid_search(db, load_user(db, corpus, name), BROAD_QUERY, limit=50, candidates=50)
    assert hits
    assert {hit.document_title for hit in hits} <= VISIBLE[name]


@pytest.mark.parametrize("name,query,forbidden", LEAK_CASES)
def test_hidden_text_never_comes_back_by_any_search(db, corpus, fakes, name, query, forbidden):
    user = load_user(db, corpus, name)
    vector = fakes.embedder.embed_query(query)
    results = (
        keyword_search(db, user, query, limit=50)
        + vector_search(db, user, vector, fakes.embedder.model_name, limit=50)
        + hybrid_search(db, user, query, limit=50, candidates=50)
    )
    assert results
    assert all(forbidden not in hit.content for hit in results)


def test_extra_roles_give_managers_one_more_document_than_employees():
    assert VISIBLE["neha"] - VISIBLE["ravi"] == {"Performance Review Policy"}