from sqlalchemy import and_, any_, literal, or_
from sqlalchemy.sql.elements import ColumnElement

from app.models.document_model import Document
from app.models.user_model import User


def document_access_clause(user: User) -> ColumnElement[bool]:
    conditions = [
        Document.category == "public",
        literal(user.role) == any_(Document.allowed_roles),
    ]
    # user with no department matches no department document (fail closed)
    if user.department is not None:
        conditions.append(
            and_(Document.category == "department", Document.department == user.department)
        )
    return or_(*conditions)

# Chunks may only be searched if their document is ready AND the user may read it
def retrievable_clause(user: User) -> ColumnElement[bool]:
    return and_(Document.status == "ready", document_access_clause(user))