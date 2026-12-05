import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePath

from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

MAX_PDF_PAGES = 300
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_DOCX_ZIP_ENTRIES = 2000
MAX_TEXT_CHARS = 2_000_000


class IngestionError(Exception):
    """a document could not be processed. The message is a short reason code, never file content."""


@dataclass(frozen=True)
class Page:
    number: int | None  # none for formats without fixed pages (DOCX)
    text: str


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")  # postgres cannot store NUL characters
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf(data: bytes) -> list[Page]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise IngestionError("pdf_encrypted")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise IngestionError("pdf_too_many_pages")
        pages = [
            Page(number=index, text=clean_text(page.extract_text() or ""))
            for index, page in enumerate(reader.pages, start=1)
        ]
    except IngestionError:
        raise
    except Exception as exc:  # parsers can raise many types on broken files
        raise IngestionError("pdf_unreadable") from exc
    return [page for page in pages if page.text]


def _extract_docx(data: bytes) -> list[Page]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            too_many = len(entries) > MAX_DOCX_ZIP_ENTRIES
            too_big = sum(entry.file_size for entry in entries) > MAX_DOCX_UNCOMPRESSED_BYTES
            if too_many or too_big:
                raise IngestionError("docx_too_large")

        document = DocxDocument(io.BytesIO(data))
        blocks: list[str] = []
        for child in document.element.body.iterchildren():  # keeps document order
            if child.tag.endswith("}p"):
                blocks.append(Paragraph(child, document).text)
            elif child.tag.endswith("}tbl"):
                rows = [
                    " | ".join(cell.text.strip() for cell in row.cells)
                    for row in Table(child, document).rows
                ]
                blocks.append("\n".join(rows))  # a table stays together as one block
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError("docx_unreadable") from exc

    text = clean_text("\n\n".join(blocks))
    return [Page(number=None, text=text)] if text else []


def extract_pages(filename: str, data: bytes) -> list[Page]:
    suffix = PurePath(filename).suffix.lower()
    if suffix == ".pdf":
        pages = _extract_pdf(data)
    elif suffix == ".docx":
        pages = _extract_docx(data)
    else:
        raise IngestionError("unsupported_type")

    if not pages:
        raise IngestionError("no_extractable_text")
    if sum(len(page.text) for page in pages) > MAX_TEXT_CHARS:
        raise IngestionError("text_too_long")
    return pages