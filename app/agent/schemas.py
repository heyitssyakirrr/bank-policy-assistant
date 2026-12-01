"""The contracts the LLM must fill (structured output), PROJECT_PLAN §5.4.

Kept flat, with Literal enums and short field descriptions: Flash-Lite
models fill simple schemas far more reliably than nested or free-form ones.
Every LLM output is still sanitised by code after validation.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.core.documents import DOCUMENT_CODES

DocCode = Literal[DOCUMENT_CODES]  # the manifest's codes: "card", "pf", ...
# must: the bank must (S); should_or_may: the bank should or may (G); action: a step the
# documents give the customer (report, complain, refer to FMOS); information: background.
Obligation = Literal["must", "should_or_may", "action", "information"]
AnswerStatus = Literal["answered", "partially_answered", "not_covered"]
Route = Literal["search", "lookup", "search_and_lookup", "clarify", "out_of_scope", "small_talk"]
Mode = Literal["agentic", "traditional"]  # which graph answers: the LLM decides, or a fixed line

DISCLAIMER = "Based on BNM policy documents. Not legal or financial advice: check your bank's own terms."


class SearchRequest(BaseModel):
    query: str = Field(description="A self-contained search query in the documents' own wording")
    documents: list[DocCode] = Field(default_factory=list, description="[] searches all documents")


class ParagraphRef(BaseModel):
    document: DocCode | None = Field(description="null only when the user did not say which document")
    paragraph_id: str = Field(description='e.g. "9.6", "21.2"')


class QueryPlan(BaseModel):
    route: Route
    standalone_question: str = Field(description="The question rewritten to stand alone, using the chat history")
    searches: list[SearchRequest] = Field(default_factory=list, description="1-3 searches; one per part")
    paragraph_refs: list[ParagraphRef] = Field(default_factory=list)
    clarifying_question: str | None = None
    reasoning: str = Field(description="One sentence explaining the route, shown to the user")
    chat_title: str = Field(default="", description="A 3-6 word title for this chat, e.g. 'Scam refund after SMS link'")


class EvidenceReview(BaseModel):
    relevant_evidence: list[str] = Field(description='IDs of the passages that help answer, e.g. ["E1", "E4"]')
    is_sufficient: bool
    missing_information: str | None = None
    follow_up_searches: list[SearchRequest] = Field(default_factory=list)
    cross_references: list[ParagraphRef] = Field(default_factory=list)


class Statement(BaseModel):
    text: str
    obligation: Obligation
    evidence_ids: list[str] = Field(description='The passages supporting this statement, e.g. ["E3"]')
    quote: str = Field(description="Exact words copied from one cited passage that support the statement")
    topic: str = Field(description="Which part of the question this statement answers")


class GroundedAnswer(BaseModel):
    status: AnswerStatus
    summary: str = Field(description="The direct answer to the customer's situation, in 1-2 plain sentences")
    statements: list[Statement] = Field(default_factory=list)
    gaps: str | None = Field(default=None, description="One short sentence on what BNM's rules don't say, or null")
    suggested_questions: list[str] = Field(
        default_factory=list,
        description="Up to 2 short questions the customer may ask next, answerable from the passages",
    )
