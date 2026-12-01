"""What the API returns for a turn: the answer with its citations resolved.

The generator cites E-labels; here code maps each label back to the stored
citation, the S/G marker, a text snippet and a link to the PDF page. The
same view serves the live answer and the conversation history.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel

from app.agent.evidence import long_date
from app.agent.schemas import DISCLAIMER
from app.agent.steps import STEP_TITLES
from app.core.config import local_today
from app.core.documents import policy_documents, short_title
from app.db.models import Turn, TurnEvent

SNIPPET_CHARS = 400


class SourceView(BaseModel):
    id: str  # "E3"
    label: str  # "Credit Card PD 13.3 (S)": the reference in full, shown on hover
    paragraph: str = ""  # "13.3", "App. III para 1": the citation chip's text
    citation: str  # "Credit Card and Credit Card-i Policy Document, para 13.3 (S), p. 8"
    document: str
    provision: str | None  # "S" | "G" | None
    example: str | None = None  # an example box's title ("Good practices")
    applies_to: str | None = None  # "Islamic credit cards (credit card-i)": that product only
    not_in_force_until: str | None = None  # "1 January 2027": the rule takes effect then
    snippet: str
    pdf_url: str  # relative to the API: "/documents/card.pdf#page=8"


class StepView(BaseModel):
    node: str  # "review_evidence"
    title: str  # "Review": the step timeline's label
    lines: list[str]  # what the step did, in plain English
    ms: int  # time since the turn started


class StatementView(BaseModel):
    text: str
    obligation: str  # "must" | "should_or_may" | "action" | "information"
    quote: str
    topic: str
    sources: list[str]  # E-labels, each present in TurnView.sources


class TurnView(BaseModel):
    turn_id: uuid.UUID
    conversation_id: uuid.UUID
    mode: str
    question: str
    standalone_question: str | None
    pii_masked: list[str]
    outcome: str
    status: str
    summary: str
    statements: list[StatementView]
    gaps: str | None
    suggested_questions: list[str] = []  # the generator's next questions for the customer (cleaned by code)
    sources: list[SourceView]  # only the passages the answer cites
    verified: bool
    notes: list[str]
    steps: list[StepView]  # the step timeline (the "finish" node and empty steps left out)
    llm_calls: int
    input_tokens: int
    output_tokens: int
    latency_ms: int
    models: list[str]
    disclaimer: str = DISCLAIMER
    created_at: datetime | None = None


DOCUMENT_FILES = {d.code: d.file for d in policy_documents()}


def pdf_path(document: str) -> str:
    return f"/documents/{document}.pdf"


def pdf_url(document: str, page: int) -> str:
    """Opens the browser's PDF viewer at the cited page."""
    return f"{pdf_path(document)}#page={page}"


def not_in_force_until(evidence: dict[str, Any], today: date) -> str | None:
    """'1 January 2027' for a stored passage not yet in force (its date is an ISO string in the audit log)."""
    effective = evidence.get("effective_from")
    starts = date.fromisoformat(effective) if isinstance(effective, str) else effective
    return long_date(starts) if starts and starts > today else None


def source_view(evidence: dict[str, Any], today: date | None = None) -> SourceView:
    text = evidence["text"]
    scope = evidence.get("scope", "main")
    paragraph = evidence.get("paragraph_id") or "table"
    if scope != "main":  # appendices reuse paragraph numbers: "Credit Card PD App. III para 1"
        paragraph = f"{scope.replace('Appendix', 'App.')} para {paragraph}"
    example = evidence.get("example")
    marker = f", {example.lower()}" if example else f" ({evidence['provision']})" if evidence.get("provision") else ""
    return SourceView(
        id=evidence["id"],
        label=f"{short_title(evidence['document'])} {paragraph}{marker}",
        paragraph=paragraph,
        citation=evidence["citation"],
        document=evidence["document"],
        provision=evidence.get("provision"),
        example=example,
        applies_to=evidence.get("applies_to"),
        not_in_force_until=not_in_force_until(evidence, today or local_today()),
        snippet=text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS].rsplit(" ", 1)[0] + " …",
        pdf_url=pdf_url(evidence["document"], evidence["page"]),
    )


def turn_view(turn: Turn, events: Sequence[TurnEvent]) -> TurnView:
    answer = turn.answer or {}
    statements = answer.get("statements", [])
    cited = dict.fromkeys(i for s in statements for i in s["evidence_ids"])
    evidence = {e["id"]: e for e in turn.evidence}
    verifications = turn.verification or []
    return TurnView(
        turn_id=turn.id,
        conversation_id=turn.conversation_id,
        mode=turn.mode,
        question=turn.question,
        standalone_question=turn.standalone_question,
        pii_masked=turn.pii_masked,
        outcome=turn.outcome,
        status=turn.status,
        summary=answer.get("summary", ""),
        statements=[
            StatementView(
                text=s["text"],
                obligation=s["obligation"],
                quote=s["quote"],
                topic=s["topic"],
                sources=s["evidence_ids"],
            )
            for s in statements
        ],
        gaps=answer.get("gaps"),
        suggested_questions=answer.get("suggested_questions", []),
        sources=[source_view(evidence[i]) for i in cited if i in evidence],
        verified=bool(verifications) and not verifications[-1].get("serious"),
        notes=turn.notes,
        steps=[
            StepView(node=e.node, title=STEP_TITLES[e.node], lines=e.lines, ms=e.ms)
            for e in events
            if e.node in STEP_TITLES and e.lines
        ],
        llm_calls=turn.llm_calls,
        input_tokens=turn.input_tokens,
        output_tokens=turn.output_tokens,
        latency_ms=turn.latency_ms,
        models=turn.models,
        created_at=turn.created_at,
    )
