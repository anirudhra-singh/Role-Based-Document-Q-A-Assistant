import uuid
from sqlalchemy import select
from pathlib import PureWindowsPath

from sqlalchemy.orm import Session

from app.core.constants import CATEGORY_BASE_ROLES
from app.models.document_model import Document
from app.models.user_model import User
from app.schemas.document_schemas import DocumentUploadMeta
from app.services.access_service import document_access_clause
from app.services import audit_service

FILE_SIGNATURES = {
    ".pdf": b"%PDF-",
    ".docx": b"PK\x03\x04",  # DOCX is a ZIP archive
}


class EmptyFileError(Exception):
    pass


class FileTooLargeError(Exception):
    pass


class UnsupportedFileTypeError(Exception):
    pass


def safe_filename(name: str | None) -> str:
    base = PureWindowsPath(name or "").name  # handles both / and \ separators
    base = "".join(ch for ch in base if ch.isprintable())[:255]
    return base or "unnamed"


def validate_file(filename: str, data: bytes, max_bytes: int) -> None:
    if not data:
        raise EmptyFileError
    if len(data) > max_bytes:
        raise FileTooLargeError
    signature = FILE_SIGNATURES.get(PureWindowsPath(filename).suffix.lower())
    if signature is None or not data.startswith(signature):
        raise UnsupportedFileTypeError


def compute_allowed_roles(category: str, extra_roles: list[str]) -> list[str]:
    """Server decides who may read. The uploader never supplies allowed_roles."""
    return sorted(set(CATEGORY_BASE_ROLES[category]) | set(extra_roles))


def create_document(
    db: Session,
    uploader: User,
    meta: DocumentUploadMeta,
    filename: str | None,
    data: bytes,
    max_bytes: int,
) -> Document:
    safe_name = safe_filename(filename)
    validate_file(safe_name, data, max_bytes)

    document = Document(
        title=meta.title,
        category=meta.category,
        department=meta.department,
        allowed_roles=compute_allowed_roles(meta.category, meta.extra_roles),
        status="pending",
        original_filename=safe_name,
        file_data=data,
        uploaded_by=uploader.id,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document

def list_readable_documents(db: Session, user: User, limit: int, offset: int) -> list[Document]:
    stmt = (
        select(Document)
        .where(document_access_clause(user))
        .order_by(Document.created_at, Document.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def get_readable_document(db: Session, user: User, document_id: uuid.UUID) -> Document | None:
    return db.scalar(
        select(Document).where(Document.id == document_id, document_access_clause(user))
    )


def delete_readable_document(db: Session, user: User, document_id: uuid.UUID) -> bool:
    document = get_readable_document(db, user, document_id)
    if document is None:
        return False
    db.delete(document) 
    audit_service.add_event(db, actor_id=user.id, action="document.delete", target_id=document_id)
    db.commit()
    return True

def list_my_uploads(db: Session, user: User, limit: int, offset: int) -> list[Document]:
    stmt = (
        select(Document)
        .where(Document.uploaded_by == user.id)
        .order_by(Document.created_at.desc(), Document.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))