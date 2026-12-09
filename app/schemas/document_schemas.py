import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.constants import CATEGORIES, ROLES

class DocumentUploadMeta(BaseModel):

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    category: str
    department: str | None = Field(default=None, max_length=100)
    extra_roles: list[str] = Field(default_factory=list, max_length=len(ROLES))

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title cannot be blank")
        return value

    @field_validator("category")
    @classmethod
    def category_known(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(CATEGORIES)}")
        return value

    @field_validator("department")
    @classmethod
    def clean_department(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None  # empty string means "no department"

    @field_validator("extra_roles")
    @classmethod
    def extra_roles_known(cls, value: list[str]) -> list[str]:
        if any(role not in ROLES for role in value):
            raise ValueError(f"extra_roles must only contain: {', '.join(ROLES)}")
        return sorted(set(value))

    @model_validator(mode="after")
    def department_required_for_department_docs(self) -> "DocumentUploadMeta":
        if self.category == "department" and self.department is None:
            raise ValueError("department is required when category is 'department'")
        return self


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    category: str
    department: str | None
    allowed_roles: list[str]
    status: str
    original_filename: str
    created_at: datetime

class UploadStatusOut(BaseModel):
    """What an uploader may see about their own uploads. Metadata only, never content."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    category: str
    status: str
    failure_reason: str | None
    original_filename: str
    created_at: datetime