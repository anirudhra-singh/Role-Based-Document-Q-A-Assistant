import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import CATEGORIES, DOCUMENT_STATUSES, ROLES
from app.db.session import Base


def _sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(f"category IN ({_sql_list(CATEGORIES)})", name="ck_documents_category"),
        CheckConstraint(f"status IN ({_sql_list(DOCUMENT_STATUSES)})", name="ck_documents_status"),
        CheckConstraint(
            "category <> 'department' OR department IS NOT NULL",
            name="ck_documents_department_required",
        ),
        CheckConstraint(
            f"allowed_roles <@ ARRAY[{_sql_list(ROLES)}]::text[]",
            name="ck_documents_allowed_roles_known",
        ),
        CheckConstraint("cardinality(allowed_roles) > 0", name="ck_documents_allowed_roles_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    allowed_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    failure_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )