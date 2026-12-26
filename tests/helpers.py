import uuid
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models.user_model import User
from app.schemas.document_schemas import DocumentUploadMeta
from app.services import document_service
from app.services.ingestion_service import ingest_document
from scripts.seed_content import SEED_DOCUMENTS
from scripts.seed_documents import build_docx, build_file, build_pdf  

TEST_PASSWORD = "Test-Password-12345"
PASSWORD_HASH = hash_password(TEST_PASSWORD)  

DEMO = {
    "ravi": ("ravi@example.com", "Ravi", "employee", "Engineering"),
    "neha": ("neha@example.com", "Neha", "manager", "Engineering"),
    "amit": ("amit@example.com", "Amit", "hr", "HR"),
    "priya": ("priya@example.com", "Priya", "admin", "IT"),
    "ceo": ("ceo@example.com", "CEO", "executive", "Management"),
}

ALL_TITLES = [seed.title for seed in SEED_DOCUMENTS]
_PUBLIC = {"Leave Policy", "Holiday List 2026", "IT Guide"}

# access matrix who may read which document
VISIBLE = {
    "ravi": _PUBLIC | {"Engineering Handbook"},
    "neha": _PUBLIC | {"Engineering Handbook", "Performance Review Policy"},
    "amit": _PUBLIC | {"HR Salary Bands", "Performance Review Policy"},
    "priya": _PUBLIC | {"Engineering Handbook", "Finance Handbook"},
    "ceo": set(ALL_TITLES),
}

REFUSAL = "I couldn't find that information in the documents you have access to."


@dataclass
class Corpus:
    user_ids: dict[str, uuid.UUID]
    doc_ids: dict[str, uuid.UUID]


def auth_headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def seed_users(db) -> dict[str, User]:
    users = {}
    for name, (email, full_name, role, department) in DEMO.items():
        user = User(
            email=email,
            full_name=full_name,
            role=role,
            department=department,
            password_hash=PASSWORD_HASH,
        )
        db.add(user)
        users[name] = user
    db.commit()
    return users


_FILES: dict[str, bytes] = {}


def seed_documents(db, users: dict[str, User]) -> dict[str, uuid.UUID]:
    by_email = {user.email: user for user in users.values()}
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    ids: dict[str, uuid.UUID] = {}
    for seed in SEED_DOCUMENTS:
        if seed.title not in _FILES:
            _FILES[seed.title] = build_file(seed)
        meta = DocumentUploadMeta(
            title=seed.title,
            category=seed.category,
            department=seed.department,
            extra_roles=list(seed.extra_roles),
        )
        document = document_service.create_document(
            db, by_email[seed.uploader_email], meta, seed.filename, _FILES[seed.title], max_bytes
        )
        ids[seed.title] = document.id
    for document_id in ids.values():
        ingest_document(document_id)
    return ids