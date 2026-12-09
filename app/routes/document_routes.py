from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.constants import UPLOAD_ROLES
from app.dependencies import get_db, require_roles
from app.models.document_model import Document
from app.models.user_model import User
from app.schemas.document_schemas import DocumentOut, DocumentUploadMeta
from app.services import document_service
from app.services.ingestion_service import ingest_document

router = APIRouter(prefix="/documents", tags=["documents"])


def upload_meta(
    title: str = Form(...),
    category: str = Form(...),
    department: str | None = Form(None),
    extra_roles: list[str] = Form([]),
) -> DocumentUploadMeta:
    try:
        return DocumentUploadMeta(
            title=title, category=category, department=department, extra_roles=extra_roles
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors())


@router.post("/upload", response_model=DocumentOut, status_code=202)
def upload_document(
    background_tasks: BackgroundTasks,
    meta: DocumentUploadMeta = Depends(upload_meta),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*UPLOAD_ROLES)),
) -> Document:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)  # never read more than one byte past the limit

    try:
        document = document_service.create_document(
            db, user, meta, file.filename, data, max_bytes
        )
    except document_service.EmptyFileError:
        raise HTTPException(status_code=400, detail="The file is empty")
    except document_service.FileTooLargeError:
        raise HTTPException(status_code=413, detail="File too large")
    except document_service.UnsupportedFileTypeError:
        raise HTTPException(status_code=415, detail="Only PDF and DOCX files are supported")

# its runs after the response is sent
    background_tasks.add_task(ingest_document, document.id)  
    return document