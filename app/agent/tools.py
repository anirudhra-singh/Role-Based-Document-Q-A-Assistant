from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.models.ticket_model import Ticket
from app.models.user_model import User
from app.services.retrieval_service import RetrievedChunk, hybrid_search


def make_search_tool(db: Session, user: User):
    @tool(description="Search company documents that the current user is allowed to read.")
    def search_documents(query: str) -> list[RetrievedChunk]:
        return hybrid_search(db, user, query)  
    return search_documents


def make_ticket_tool(db: Session, user: User):
    @tool(description="Create an IT support ticket for the current user.")
    def create_it_ticket(title: str, description: str) -> Ticket:
        ticket = Ticket(
            user_id=user.id,
            title=title.strip()[:120],
            description=description.strip()[:1000],
        )
        db.add(ticket)
        db.flush()  
        return ticket

    return create_it_ticket
