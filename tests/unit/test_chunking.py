import pytest

from app.services.chunking_service import split_pages
from app.services.parsing_service import Page


def test_chunks_never_exceed_the_size():
    pages = [Page(1, " ".join(f"word{i}" for i in range(400)))]
    chunks = split_pages(pages, chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 1
    assert all(len(chunk.content) <= 200 for chunk in chunks)


def test_page_numbers_are_kept():
    pages = [Page(1, "alpha " * 200), Page(2, "beta " * 200)]
    chunks = split_pages(pages, chunk_size=300, chunk_overlap=50)
    assert {chunk.page_number for chunk in chunks} == {1, 2}
    assert all("alpha" in c.content for c in chunks if c.page_number == 1)
    assert all("beta" in c.content for c in chunks if c.page_number == 2)


def test_neighbouring_chunks_overlap():
    pages = [Page(1, " ".join(f"w{i}" for i in range(200)))]
    chunks = split_pages(pages, chunk_size=100, chunk_overlap=30)
    for first, second in zip(chunks, chunks[1:]):
        assert set(first.content.split()) & set(second.content.split())


def test_blank_page_gives_no_chunks():
    assert split_pages([Page(1, "   \n  ")], chunk_size=100, chunk_overlap=10) == []


def test_short_text_is_one_chunk():
    chunks = split_pages([Page(None, "A short policy sentence.")], 2000, 300)
    assert len(chunks) == 1 and chunks[0].page_number is None


def test_overlap_larger_than_size_is_rejected():
    with pytest.raises(ValueError):
        split_pages([Page(1, "some text")], chunk_size=100, chunk_overlap=200)