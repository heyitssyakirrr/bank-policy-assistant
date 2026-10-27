"""Choosing the final chunks the LLM will read, after reranking.

The reranker orders candidates by relevance and the top N are kept, with
one rule on top: NAMED PARAGRAPHS ARE NEVER DROPPED. If the question names
a paragraph ("13.3"), that chunk is guaranteed a place, whatever its rerank
score.

(v1 also collapsed the AML rules repeated per sector, 14A-14D; the v2
documents don't repeat rules, so that step is gone: PROJECT_PLAN §14.3.)

A pure function (data in, data out, no API calls), tested in tests/test_rerank.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.services.retrieval_service import RankedChunk


@dataclass(frozen=True, slots=True)
class Candidate:
    """A retrieval candidate plus what the reranker said about it."""

    chunk: RankedChunk
    fused_rank: int  # 1-based position before reranking (exact matches first, then RRF)
    rerank_score: float | None = None  # None if reranking was skipped (fallback)

    @property
    def id(self) -> str:
        return self.chunk.id

    @property
    def exact_match(self) -> bool:
        return self.chunk.exact_match


@dataclass(frozen=True, slots=True)
class Selection:
    final: list[Candidate]


def select_final(candidates: Sequence[Candidate], top_n: int) -> Selection:
    """Best-first candidates -> the final top_n, named paragraphs guaranteed."""
    final = list(candidates[:top_n])
    # Each named paragraph left out replaces the lowest-ranked chunk that isn't one.
    for missing in (c for c in candidates[top_n:] if c.exact_match):
        replaceable = [pos for pos, c in enumerate(final) if not c.exact_match]
        if not replaceable:
            break
        final[replaceable[-1]] = missing
    order = {c.id: pos for pos, c in enumerate(candidates)}
    final.sort(key=lambda c: order[c.id])  # keep best-first order
    return Selection(final=final)
