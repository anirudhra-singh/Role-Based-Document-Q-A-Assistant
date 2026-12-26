import uuid

from app.services.retrieval_service import RetrievedChunk, reciprocal_rank_fusion


def chunk(number: int, similarity: float | None = None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid.UUID(int=number),
        document_id=uuid.UUID(int=1000 + number),
        document_title=f"Doc {number}",
        page_number=1,
        content=f"content {number}",
        score=0.0,
        similarity=similarity,
    )


def ids(results):
    return [result.chunk_id.int for result in results]


def test_same_ranking_keeps_its_order():
    ranking = [chunk(1), chunk(2), chunk(3)]
    assert ids(reciprocal_rank_fusion([ranking, ranking])) == [1, 2, 3]


def test_a_chunk_in_both_lists_beats_chunks_in_one():
    first = [chunk(1), chunk(2)]
    second = [chunk(3), chunk(1)]
    assert ids(reciprocal_rank_fusion([first, second])) == [1, 3, 2]


def test_scores_follow_the_formula():
    results = reciprocal_rank_fusion([[chunk(1)], [chunk(1)]], k=60)
    assert results[0].score == 2 / 61


def test_empty_inputs():
    assert reciprocal_rank_fusion([[], []]) == []
    assert ids(reciprocal_rank_fusion([[chunk(1)], []])) == [1]


def test_limit_is_respected():
    ranking = [chunk(number) for number in range(1, 8)]
    assert len(reciprocal_rank_fusion([ranking], limit=3)) == 3


def test_no_duplicate_chunks():
    results = reciprocal_rank_fusion([[chunk(1), chunk(2)], [chunk(2), chunk(1)]])
    assert sorted(ids(results)) == [1, 2]


def test_ties_come_out_in_a_stable_order():
    first = reciprocal_rank_fusion([[chunk(2)], [chunk(1)]])
    second = reciprocal_rank_fusion([[chunk(2)], [chunk(1)]])
    assert ids(first) == ids(second)


def test_similarity_comes_from_the_vector_list_only():
    keyword_only, vector_hit = chunk(1), chunk(2, similarity=0.7)
    results = {r.chunk_id.int: r for r in reciprocal_rank_fusion([[keyword_only], [vector_hit]])}
    assert results[1].similarity is None
    assert results[2].similarity == 0.7