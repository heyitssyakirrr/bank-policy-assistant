"""Tests for reranking and final selection. No Cohere key needed: a fake
reranker and a fake Cohere client stand in for the API."""

from types import SimpleNamespace

import pytest

from app.llm.cache import ResponseCache
from app.llm.rate_limit import SlidingWindowLimiter
from app.services import search_service
from app.services.rerank_service import CachedReranker, CohereReranker, NoReranker, RerankScore
from app.services.retrieval_service import ParagraphLookup, RankedChunk, RetrievalResult
from app.services.search_service import SearchService
from app.services.selection import Candidate, select_final


def chunk(cid: str, text: str, exact: bool = False, pid: str | None = None) -> RankedChunk:
    payload = {"text": text, "embed_text": f"[header] {text}", "paragraph_id": pid, "citation": cid}
    return RankedChunk(id=cid, payload=payload, rrf_score=0.0, dense_rank=None, sparse_rank=None, exact_match=exact)


def cands(*chunks: RankedChunk) -> list[Candidate]:
    return [Candidate(c, fused_rank=i) for i, c in enumerate(chunks, start=1)]


# ---------------------------------------------------------------- final selection


def test_the_top_n_are_kept_in_reranked_order():
    final = select_final(cands(*(chunk(f"x{i}", f"text {i}") for i in range(5))), top_n=3).final
    assert [c.id for c in final] == ["x0", "x1", "x2"]


def test_named_paragraph_is_never_dropped():
    others = [chunk(f"x{i}", f"unrelated text number {i}") for i in range(6)]
    named = chunk("13.3", "S 13.3 Issuer shall provide cardholders with a grace period.", exact=True)
    final = select_final(cands(*others, named), top_n=3).final  # named ranked last
    assert [c.id for c in final] == ["x0", "x1", "13.3"]  # it replaces the lowest-ranked chunk


def test_several_named_paragraphs_fill_the_slots_before_anything_else():
    named = [chunk(f"n{i}", f"named {i}", exact=True) for i in range(3)]
    final = select_final(cands(chunk("x", "other"), *named), top_n=2).final
    assert [c.id for c in final] == ["n0", "n1"]


# ---------------------------------------------------------------- the search service


class FakeRetrieval:
    def __init__(self, chunks):
        self.chunks = chunks

    def retrieve(self, question, documents=(), paragraph_refs=None):
        self.documents = documents
        return RetrievalResult(question, self.chunks, [], [], [], {"embed": 1.0, "search": 1.0})


class ScoreByKeyword:
    """Fake reranker: a document scores 1.0 if it contains the keyword."""

    def __init__(self, keyword):
        self.keyword = keyword

    def rerank(self, query, documents):
        scores = [RerankScore(i, 1.0 if self.keyword in d else 0.1) for i, d in enumerate(documents)]
        return sorted(scores, key=lambda s: -s.score)


class BrokenReranker:
    def rerank(self, query, documents):
        raise RuntimeError("429 quota exhausted")


def test_reranker_reorders_candidates():
    retrieval = FakeRetrieval([chunk("a", "minimum monthly repayment"), chunk("b", "late payment charge of 1%")])
    result = SearchService(retrieval, ScoreByKeyword("late payment"), top_n=2).search("late fee on my card")
    assert [c.id for c in result.final] == ["b", "a"]
    assert result.final[0].fused_rank == 2 and result.final[0].rerank_score == 1.0  # moved from #2 to #1
    assert result.reranked


def test_reranker_failure_falls_back_to_fused_order():
    retrieval = FakeRetrieval([chunk("a", "first"), chunk("b", "second")])
    result = SearchService(retrieval, BrokenReranker(), top_n=2).search("anything")
    assert not result.reranked and [c.id for c in result.final] == ["a", "b"]


def test_search_passes_the_document_filter_and_records_it():
    retrieval = FakeRetrieval([chunk("a", "first")])
    result = SearchService(retrieval, ScoreByKeyword("x"), top_n=2).search("q", documents=["card"])
    assert retrieval.documents == ["card"] and result.documents == ["card"]


def test_cached_reranker_calls_the_api_once_per_query(tmp_path):
    calls = []

    class Counting(ScoreByKeyword):
        def rerank(self, query, documents):
            calls.append(query)
            return super().rerank(query, documents)

    reranker = CachedReranker(Counting("b"), ResponseCache(tmp_path / "c.sqlite"), "m")
    first = reranker.rerank("q", ["a", "b"])
    assert reranker.rerank("q", ["a", "b"]) == first and calls == ["q"]


# ---------------------------------------------------------------- Cohere adapter (fake client)


def test_cohere_reranker_sends_all_documents_and_maps_scores():
    calls = []

    class FakeClient:
        def rerank(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                results=[SimpleNamespace(index=1, relevance_score=0.9), SimpleNamespace(index=0, relevance_score=0.2)]
            )

    reranker = CohereReranker(
        api_key="", model="rerank-v4.0-pro", calls_per_minute=10, client=FakeClient(), limiter=SlidingWindowLimiter(10)
    )
    scores = reranker.rerank("q", ["doc a", "doc b"])
    assert scores == [RerankScore(1, 0.9), RerankScore(0, 0.2)]
    assert calls[0]["top_n"] == 2 and calls[0]["model"] == "rerank-v4.0-pro"


def test_missing_cohere_key_fails_clearly():
    with pytest.raises(ValueError, match="COHERE_API_KEY"):
        CohereReranker(api_key="", model="m", calls_per_minute=10)


def test_search_lookup_returns_named_paragraphs_as_exact_matches():
    class Lookup:
        def lookup(self, refs):
            return [SimpleNamespace(id="x", payload={"paragraph_id": refs[0].paragraph_id})]

    found = SearchService(Lookup(), BrokenReranker()).lookup([ParagraphLookup("card", "13.3")])
    assert [c.id for c in found] == ["x"] and found[0].exact_match


def test_no_cohere_key_means_no_reranking_not_a_crash(monkeypatch):
    monkeypatch.setattr(search_service.settings, "cohere_api_key", "")
    service = search_service.build_search_service()
    assert isinstance(service._reranker, NoReranker)
