"""The verifier: code checks the generator's citations (PROJECT_PLAN §5.4, §14.3).

| # | Check                                              | If it fails                    |
|---|----------------------------------------------------|--------------------------------|
| 1 | every cited ID is evidence the model was given     | drop the ID (fix)              |
| 2 | every statement still has >= 1 valid ID            | drop the statement (fix)       |
| 3 | the quote appears in one of its cited passages     | serious                        |
| 4 | a "must" statement doesn't cite only G paragraphs  | serious                        |
|   | or example boxes                                   |                                |
| 5 | status agrees with content                         | correct the status (fix)       |
| 6 | something valid is left                            | becomes not_covered (refusal)  |
| 7 | no cross-reference left out: a cited passage that  | incomplete                     |
|   | depends on another given passage ("as required     |                                |
|   | under paragraph 11.4") is answered with it         |                                |
| 8 | the summary gives the month and year of a cited    | code adds "This applies from   |
|   | rule not yet in force                              | 1 January 2027." (fix)         |
| 9 | at most MAX_STATEMENTS statements                  | keep the first ones (fix)      |
| 10| an "action" or "information" telling the customer  | drop the statement (fix)       |
|   | to complain or escalate cites a passage about it   |                                |

Check 10 catches the line generators like to end on ("If your bank did not
follow these rules, you can complain to it") cited to a passage about card
fees: true in life, but not what the cited passage says. In the first v2
evaluation such lines were 16 of the 17 statements the judge marked
unsupported. Replayed on that run, check 10 drops 15 statements (14 judged
unsupported, 1 partly) and none the judge supported. A "must" or
"should_or_may" with a complaint clause tacked on is left alone: it still
states a real rule. The summary is not rewritten, so it may still mention
complaining (1 answer of the 15).

Fixes are applied silently and recorded. Serious problems get one
regeneration with feedback (the graph decides that); if they persist,
`finalize` removes the bad statements and downgrades the status. An
incomplete answer also gets the one regeneration, but if it stays
incomplete it is kept as it is: nothing in it is wrong, only missing.

Check 4 flags only G: appendix paragraphs and tables carry no S/G marker
(e.g. Complaints Handling Appendix II, the turnaround times), and they can
state obligations. Presenting *guidance* as an obligation is the error to
catch, and so is presenting an example box ("Good practices") as one (the
check keeps its name, must_cites_only_guidance: a box counts as guidance
here). Check 4 looks at the cited passages the quote comes from, so citing
an S paragraph alongside does not let a quote from guidance pass as a "must".

Check 8 is about the summary, the sentence a customer reads first. Each
statement resting on a rule not yet in force gets a "From 1 January 2027"
badge from code (the API's `not_in_force_until`), so its text needn't repeat
the date (requiring it made the generator date every line, and a regeneration
that missed one cut a correct answer). The date is a fact code knows, so a
summary without it is fixed by code, not regenerated. Dates in an "effective
note" (Credit Card 21.2: "for existing products from 1 January 2027") reach
the generator as a note and are not checked.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.agent.evidence import Evidence, cross_references, long_date
from app.agent.schemas import GroundedAnswer, Statement
from app.core.documents import COMPLAINT_DOCUMENTS

NOT_COVERED_SUMMARY = "The Bank Negara Malaysia policy documents I can search don't cover this question."
PARTIAL_SUMMARY_PREFIX = "Only part of the answer could be verified against the documents: "
MIN_QUOTE_WORDS = 3
MAX_STATEMENTS = 6  # PROJECT_PLAN §14.4: a customer reads the first few points, not a list of ten
_ELLIPSIS_RE = re.compile(r"\.{3,}|…")
_WORD_RE = re.compile(r"\w+")
_EVIDENCE_ID_RE = re.compile(r"^\[?\s*[Ee]\s*(\d+)\s*\]?$")
_COMPLAINT_STEP_RE = re.compile(r"\bcomplain|\bescalat|\bFMOS\b|\bombudsman", re.IGNORECASE)
# Not "dispute": here it means a disputed transaction under investigation (Credit Card 27, e-Banking 11.1).
_COMPLAINT_SOURCE_RE = re.compile(r"\bcomplain|\bFMOS\b|\bombudsman|\bredress", re.IGNORECASE)

CheckName = Literal[
    "unknown_id",
    "uncited",
    "quote_not_found",
    "must_cites_only_guidance",
    "status",
    "missing_cross_reference",
    "future_rule_undated",
    "too_many_statements",
    "complaint_step_unsupported",
]


class Issue(BaseModel):
    check: CheckName
    # Index of the statement: for fixes, in the answer as generated; for
    # serious issues, in the corrected answer (VerificationReport.answer).
    statement: int | None
    detail: str


class VerificationReport(BaseModel):
    answer: GroundedAnswer  # after the fixable corrections
    fixes: list[Issue] = Field(default_factory=list)
    serious: list[Issue] = Field(default_factory=list)
    incomplete: list[Issue] = Field(default_factory=list)  # check 7: worth one regeneration, never a removal

    @property
    def passed(self) -> bool:
        return not self.serious

    @property
    def complete(self) -> bool:
        return self.passed and not self.incomplete


def normalise_id(raw: str) -> str | None:
    """'E3', '[E3]', 'e 3' -> 'E3'; anything else -> None."""
    match = _EVIDENCE_ID_RE.match(raw.strip())
    return f"E{int(match.group(1))}" if match else None


def _words(text: str) -> str:
    return " ".join(_WORD_RE.findall(text.lower()))


def quote_found(quote: str, passage: str) -> bool:
    """The quote's words appear in the passage, ignoring case, punctuation
    and spacing. "..." may join fragments; each fragment needs at least
    MIN_QUOTE_WORDS words and they must appear in order, so a quote like
    "Board ... the ... shall" can't match almost any passage."""
    fragments = [f for f in (_words(f) for f in _ELLIPSIS_RE.split(quote)) if f]
    if not fragments or any(len(f.split()) < MIN_QUOTE_WORDS for f in fragments):
        return False
    haystack = f" {_words(passage)} "
    position = 0
    for fragment in fragments:
        found = haystack.find(f" {fragment} ", position)
        if found < 0:
            return False
        position = found + len(fragment) + 1
    return True


def _status_for(answer: GroundedAnswer, statements: list[Statement]) -> GroundedAnswer:
    """Checks 5 and 6: make the status agree with what is left."""
    if not statements:
        if answer.status == "not_covered":
            return answer.model_copy(update={"statements": []})
        return GroundedAnswer(status="not_covered", summary=NOT_COVERED_SUMMARY, statements=[], gaps=answer.gaps)
    status = "partially_answered" if answer.status == "not_covered" else answer.status
    return answer.model_copy(update={"status": status, "statements": statements})


def dated(text: str, day: date) -> bool:
    """The text gives this date's month and year: "1 January 2027", "January 2027", "Jan 2027"."""
    return re.search(rf"\b{day:%b}\w*\.?\s+{day.year}\b", text, re.IGNORECASE) is not None


def date_the_summary(
    answer: GroundedAnswer, cited: Sequence[Evidence], today: date
) -> tuple[GroundedAnswer, Issue | None]:
    """Check 8: the summary names when the rules it rests on take effect."""
    missing = sorted({s for e in cited if (s := e.not_in_force_until(today)) and not dated(answer.summary, s)})
    if not missing:
        return answer, None
    sentence = f"This applies from {' or '.join(long_date(day) for day in missing)}."
    issue = Issue(check="future_rule_undated", statement=None, detail=f"added to the summary: {sentence}")
    return answer.model_copy(update={"summary": f"{sentence} {answer.summary}"}), issue


def complaint_step_supported(statement: Statement, cited: Sequence[Evidence]) -> bool:
    """Check 10: a statement telling the customer to complain or escalate cites a passage
    about complaints or redress (FTFC 15, Credit Card 33, any Complaints Handling paragraph)."""
    if statement.obligation not in {"action", "information"} or not _COMPLAINT_STEP_RE.search(statement.text):
        return True
    return any(e.document in COMPLAINT_DOCUMENTS or _COMPLAINT_SOURCE_RE.search(e.text) for e in cited)


def _statement_issues(index: int, statement: Statement, cited: list[Evidence]) -> list[Issue]:
    """Checks 3 and 4 for one statement."""
    issues = []
    quoted = [e for e in cited if quote_found(statement.quote, e.text)]
    if not quoted:
        issues.append(
            Issue(
                check="quote_not_found",
                statement=index,
                detail=f"quote {statement.quote!r} is not in {', '.join(statement.evidence_ids)}",
            )
        )
    source = quoted or cited
    if statement.obligation == "must" and all(e.provision == "G" or e.example for e in source):
        issues.append(
            Issue(
                check="must_cites_only_guidance",
                statement=index,
                detail=f"'must' statement cites only guidance (G) or example boxes {', '.join(statement.evidence_ids)}",
            )
        )
    return issues


def check_answer(answer: GroundedAnswer, evidence: Sequence[Evidence], today: date) -> VerificationReport:
    """`today` comes from the graph context: Malaysia's date, or a pinned date in evaluations."""
    by_id = {e.id: e for e in evidence}
    fixes: list[Issue] = []
    kept: list[Statement] = []

    for index, statement in enumerate(answer.statements):
        valid = []
        for raw in statement.evidence_ids:
            evidence_id = normalise_id(raw)
            if evidence_id in valid:
                continue  # the same passage cited twice
            if evidence_id in by_id:
                valid.append(evidence_id)
            else:
                fixes.append(Issue(check="unknown_id", statement=index, detail=f"dropped citation {raw!r}"))
        if not valid:
            fixes.append(Issue(check="uncited", statement=index, detail=f"dropped uncited statement: {statement.text}"))
            continue
        if not complaint_step_supported(statement, [by_id[i] for i in valid]):  # check 10
            detail = f"dropped a complaint step its passages don't describe: {statement.text}"
            fixes.append(Issue(check="complaint_step_unsupported", statement=index, detail=detail))
            continue
        kept.append(statement.model_copy(update={"evidence_ids": valid}))
    if len(kept) > MAX_STATEMENTS:  # check 9: the generator lists the most important points first
        detail = f"kept the first {MAX_STATEMENTS} of {len(kept)} statements"
        fixes.append(Issue(check="too_many_statements", statement=None, detail=detail))
        kept = kept[:MAX_STATEMENTS]

    checked = _status_for(answer, kept)
    if checked.status != answer.status:
        fixes.append(Issue(check="status", statement=None, detail=f"status {answer.status} -> {checked.status}"))

    serious = [
        issue
        for index, statement in enumerate(checked.statements)
        for issue in _statement_issues(index, statement, [by_id[i] for i in statement.evidence_ids])
    ]
    cited = [by_id[i] for i in dict.fromkeys(i for s in checked.statements for i in s.evidence_ids)]
    checked, undated = date_the_summary(checked, cited, today)
    fixes += [undated] if undated else []
    return VerificationReport(
        answer=checked, fixes=fixes, serious=serious, incomplete=_missing_cross_references(checked, evidence)
    )


def _missing_cross_references(answer: GroundedAnswer, evidence: Sequence[Evidence]) -> list[Issue]:
    """Check 7: PF 11.8 says "as required under paragraph 11.4"; if 11.4 was
    given to the generator, an answer citing 11.8 must use it too."""
    cited = {i for s in answer.statements for i in s.evidence_ids}
    missing: list[Issue] = []
    for item in (e for e in evidence if e.id in cited):
        for ref in cross_references(item, evidence):
            if ref.id not in cited:
                detail = f"{item.id} depends on {ref.id} (para {ref.paragraph_id}): add what {ref.id} requires"
                missing.append(Issue(check="missing_cross_reference", statement=None, detail=detail))
    return missing


def finalize(report: VerificationReport) -> GroundedAnswer:
    """Remove statements with serious problems and downgrade the status.
    The model's summary may repeat a removed claim (e.g. guidance stated as
    an obligation), so it is replaced by the statements that survived."""
    if report.passed:
        return report.answer
    bad = {issue.statement for issue in report.serious}
    statements = [s for i, s in enumerate(report.answer.statements) if i not in bad]
    answer = _status_for(report.answer, statements)
    if not statements:
        return answer
    summary = PARTIAL_SUMMARY_PREFIX + " ".join(s.text for s in statements)
    return answer.model_copy(update={"status": "partially_answered", "summary": summary})


def regeneration_feedback(report: VerificationReport) -> str:
    statements = report.answer.statements
    lines = [f"- {statements[issue.statement].text!r}: {issue.detail}" for issue in report.serious]
    lines += [f"- {issue.detail}" for issue in report.incomplete]
    opening = "failed the citation check" if report.serious else "is incomplete"
    return (
        f"Your previous answer {opening}:\n" + "\n".join(lines) + "\nFix these: copy each quote word "
        "for word from the passage you cite, mark a statement 'must' only if an S paragraph or an unmarked "
        "passage that is not an example box states it as a requirement (write an example box as "
        "'information'), and include every cross-referenced passage."
    )
