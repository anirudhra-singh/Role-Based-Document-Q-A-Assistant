from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.parsing_service import Page


@dataclass(frozen=True)
class ChunkDraft:
    page_number: int | None
    content: str

# spliting each page separately so every chunk has an exact page number
def split_pages(pages: list[Page], chunk_size: int, chunk_overlap: int) -> list[ChunkDraft]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
    )
    drafts: list[ChunkDraft] = []
    for page in pages:
        for piece in splitter.split_text(page.text):
            piece = piece.strip()
            if piece:
                drafts.append(ChunkDraft(page_number=page.number, content=piece))
    return drafts