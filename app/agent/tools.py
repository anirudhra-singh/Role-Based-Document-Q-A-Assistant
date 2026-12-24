from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.models.user_model import User
from app.services.retrieval_service import RetrievedChunk, hybrid_search


def make_search_tool(db: Session, user: User):
    @tool(description="Search company documents that the current user is allowed to read.")
    def search_documents(query: str) -> list[RetrievedChunk]:
        return hybrid_search(db, user, query)
    return search_documents
