"""Evidence: the retrieved passages the LLM reads, each labelled E1, E2, ...

The LLM cites a label, never a paragraph number or a page, so it cannot
invent a citation. Code owns the mapping back to the stored citation
("Credit Card and Credit Card-i Policy Document, para 13.3 (S), p. 8") and to
the PDF page, and the notes a passage carries: which product it applies to,
and whether it is in force yet.

Labels are stable within a question: when new searches add passages, the
existing ones keep their labels and the new ones get the next numbers.
Labels restart at E1 for every question.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

from app.services.selection import Candidate

EvidenceSource = Literal["search", "lookup"]
# A dependency on another paragraph: "as required under paragraph 11.4", "with respect
# to paragraph 19.1", "for purposes of paragraph 9.13". A bare mention
# ("notwithstanding paragraphs 11.8 to 11.9") is not one, so it isn't followed.
_DEPENDENCY_RE = re.compile(
    r"(?:as required under|in relation to|in respect of|for (?:the )?purposes? of|subject to|pursuant to"
    r"|in accordance with|in meeting (?:the )?requirements? under|with respect to|with reference to"
    r"|in addition to|in implementing|in complying with)\s+paragraphs?\s+",
    re.IGNORECASE,
)
_PARAGRAPH_LIST_RE = re.compile(r"(?:\d{1,2}[A-Za-z]?(?:\.\d{1,2})*(?:\s*\([a-z0-9]+\))*\s*(?:,|and|to|-)?\s*)+")
_PARAGRAPH_ID_RE = re.compile(r"\d{1,2}[A-Za-z]?(?:\.\d{1,2})+")
_OTHER_DOCUMENT_RE = re.compile(r"of the\b", re.IGNORECASE)  # "... of the Guidelines on Imposition of Fees"
EXAMPLE_BOX_TAG = "callout"


def cross_reference_ids(text: str) -> set[str]:
    """Paragraph numbers this text depends on, in its own document. Lists
    ("10.3 and 10.4") give every number; ranges ("11.8 to 11.9") both ends;
    "paragraph 5.1 of the Guidelines on Imposition of Fees" is another document's."""
    ids: set[str] = set()
    for match in _DEPENDENCY_RE.finditer(text):
        listed = _PARAGRAPH_LIST_RE.match(text, match.end())
        if listed is None:
            continue
        if _OTHER_DOCUMENT_RE.match(text, listed.end()):
            continue
        ids.update(i.upper() for i in _PARAGRAPH_ID_RE.findall(listed.group(0)))
    return ids


class Evidence(BaseModel):
    id: str  # "E3"
    chunk_id: str
    document: str  # doc_code from the manifest: "card", "pf", "rrf", ...
    scope: str = "main"  # "main" or the appendix ("Appendix II"): appendices reuse paragraph numbers
    paragraph_id: str | None
    provision: Literal["S", "G"] | None  # S = obligation, G = guidance, None = not marked (appendix, table, text)
    example: str | None = None  # an example box's title ("Good practices"): an illustration, not a rule
    applies_to: str | None = None  # "Islamic credit cards (credit card-i)": a rule for that product only
    effective_from: date | None = None
    effective_note: str | None = None  # a date detail for part of the paragraph
    citation: str
    text: str  # paragraph text plus its footnotes: exactly what the LLM reads
    page: int  # 1-based PDF page (for "open PDF at page"), not the printed page number
    source: EvidenceSource
    query: str  # the search query or paragraph lookup that fetched it
    rerank_score: float | None = None

    def not_in_force_until(self, today: date) -> date | None:
        """The date this passage takes effect, if that is after today."""
        return self.effective_from if self.effective_from and self.effective_from > today else None

    def not_yet_in_force(self, today: date) -> bool:
        return self.not_in_force_until(today) is not None


def passage_text(payload: dict[str, Any]) -> str:
    footnotes = payload.get("footnotes") or []
    return "\n".join([payload.get("text", ""), *footnotes]).strip()


def example_box(payload: dict[str, Any]) -> str | None:
    """The title of the "Good practices" / "Poor practice" box (FTFC, RRF) a chunk
    comes from. Ingestion stores each box under the paragraph it illustrates, so it
    carries that paragraph's S or G marker; the box itself is an example, never the rule."""
    path = payload.get("section_path") or []
    return path[-1] if EXAMPLE_BOX_TAG in (payload.get("tags") or []) and path else None


def _citation(payload: dict[str, Any], example: str | None) -> str:
    citation = payload.get("citation", "")
    if example and payload.get("provision"):  # "para 14.4 (S), Good practice" -> "para 14.4, Good practice"
        citation = citation.replace(f" ({payload['provision']})", "", 1)
    return citation


def to_evidence(candidates: Iterable[Candidate], source: EvidenceSource, query: str) -> list[Evidence]:
    """Unlabelled evidence from a search or lookup; `merge_evidence` labels it."""
    evidence = []
    for candidate in candidates:
        payload = candidate.chunk.payload
        example = example_box(payload)
        evidence.append(
            Evidence(
                id="",
                chunk_id=candidate.id,
                document=payload["doc_code"],
                scope=payload.get("scope", "main"),
                paragraph_id=payload.get("paragraph_id"),
                provision=None if example else payload.get("provision"),
                example=example,
                applies_to=payload.get("applies_to"),
                effective_from=payload.get("effective_from"),
                effective_note=payload.get("effective_note"),
                citation=_citation(payload, example) or candidate.id,
                text=passage_text(payload),
                page=payload.get("page_start", 1),
                source=source,
                query=query,
                rerank_score=candidate.rerank_score,
            )
        )
    return evidence


def merge_evidence(current: list[Evidence], new: list[Evidence] | None) -> list[Evidence]:
    """The graph's reducer for `evidence`. Parallel searches each return
    unlabelled evidence; this appends what is new (by chunk ID) with the next
    labels E1, E2, ... Existing labels never change. `None` starts a new turn:
    no evidence."""
    if new is None:
        return []
    merged = list(current)
    seen = {e.chunk_id for e in merged}
    for item in new:
        if item.chunk_id in seen:
            continue
        seen.add(item.chunk_id)
        merged.append(item.model_copy(update={"id": f"E{len(merged) + 1}"}))
    return merged


def cross_references(item: Evidence, evidence: Sequence[Evidence]) -> list[Evidence]:
    """The other given passages this one depends on ("as required under
    paragraph 9.13"), in the same document. A fact, so code finds it. An
    example box shares its paragraph's number but is not the rule depended on."""
    named = cross_reference_ids(item.text)
    return [
        e
        for e in evidence
        if e.chunk_id != item.chunk_id
        and not e.example
        and e.document == item.document
        and e.scope == item.scope
        and e.paragraph_id in named
    ]


def long_date(day: date) -> str:
    return f"{day.day} {day:%B %Y}"  # "1 January 2027"


def evidence_notes(e: Evidence, evidence: Sequence[Evidence], today: date) -> list[str]:
    """Facts code knows about a passage, written above it for the LLM."""
    notes = []
    if linked := ", ".join(f"{r.id} (para {r.paragraph_id})" for r in cross_references(e, evidence)):
        notes.append(f"Cross-reference: {linked}")
    if e.example:
        notes.append(f"Example box ({e.example}): an illustration, not a requirement")
    if e.applies_to:
        notes.append(f"Applies to: {e.applies_to} only")
    if e.not_yet_in_force(today):
        notes.append(f"Not yet in force: takes effect on {long_date(e.effective_from)}")
    if e.effective_note:
        notes.append(f"Date note: {e.effective_note}")
    return notes


def format_evidence(evidence: Sequence[Evidence], today: date) -> str:
    """The numbered blocks shown to the LLM. Passages are data, fenced off
    so instructions inside a document can't pass as ours. Code's notes on a
    passage come first: "Cross-reference: E2 (para 10.3)", "Applies to: ...",
    "Not yet in force: takes effect on 1 January 2027". `today` comes from the
    graph context (Malaysia's date, or a pinned date in evaluations)."""
    blocks = []
    for e in evidence:
        notes = "".join(f"\n{note}" for note in evidence_notes(e, evidence, today))
        blocks.append(f'[{e.id}] {e.citation}{notes}\n"""\n{e.text}\n"""')
    return "\n\n".join(blocks) if blocks else "(no passages found)"
