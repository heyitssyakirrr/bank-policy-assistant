"""The verifier: every check in PROJECT_PLAN §5.4, on hand-made answers."""

from datetime import date

import pytest

from app.agent.evidence import Evidence
from app.agent.schemas import GroundedAnswer, Statement
from app.agent.verification import (
    NOT_COVERED_SUMMARY,
    PARTIAL_SUMMARY_PREFIX,
    check_answer,
    finalize,
    normalise_id,
    quote_found,
    regeneration_feedback,
)


def ev(eid: str, text: str, provision: str | None = "S", document: str = "card") -> Evidence:
    return Evidence(
        id=eid,
        chunk_id=f"c{eid}",
        document=document,
        paragraph_id=eid,
        provision=provision,
        citation=f"e-KYC para {eid}",
        text=text,
        page=6,
        source="search",
        query="q",
    )


TODAY = date(2026, 10, 27)


def check(answer, evidence, today=TODAY):
    return check_answer(answer, evidence, today)


EVIDENCE = [
    ev("E1", "S 8.4 A financial institution shall obtain the approval of its Board before implementing e-KYC."),
    ev("E2", "G 8.10 A financial institution may use biometric technology to verify identity.", "G"),
    ev("E3", "13. Where FAR exceeds 5%, the financial institution shall notify the Bank immediately.", None),
]


def stmt(text="x", obligation="information", ids=("E1",), quote="obtain the approval of its Board") -> Statement:
    return Statement(text=text, obligation=obligation, evidence_ids=list(ids), quote=quote, topic="t")


def answer(*statements: Statement, status="answered") -> GroundedAnswer:
    return GroundedAnswer(status=status, summary="summary", statements=list(statements))


def test_a_correct_answer_passes_unchanged():
    report = check(answer(stmt(obligation="must")), EVIDENCE)
    assert report.passed and not report.fixes and report.answer.status == "answered"


@pytest.mark.parametrize(
    ("raw", "expected"), [("E3", "E3"), ("[E3]", "E3"), ("e 3", "E3"), ("E03", "E3"), ("8.4", None)]
)
def test_evidence_ids_are_normalised(raw, expected):
    assert normalise_id(raw) == expected


def test_unknown_id_is_dropped_and_the_valid_one_kept():
    report = check(answer(stmt(ids=["E9", "[E1]"])), EVIDENCE)
    assert report.answer.statements[0].evidence_ids == ["E1"]
    assert [i.check for i in report.fixes] == ["unknown_id"] and report.passed


def test_statement_left_with_no_valid_citation_is_dropped():
    report = check(answer(stmt(ids=["E9"]), stmt(text="kept")), EVIDENCE)
    assert [s.text for s in report.answer.statements] == ["kept"]
    assert "uncited" in [i.check for i in report.fixes]


def test_no_valid_statement_left_becomes_a_refusal():
    report = check(answer(stmt(ids=["E9"])), EVIDENCE)
    assert report.answer.status == "not_covered" and report.answer.summary == NOT_COVERED_SUMMARY
    assert report.answer.statements == [] and "status" in [i.check for i in report.fixes]


def test_must_citing_only_an_example_box_is_serious():
    box = ev("E4", "The FSP establishes standard operating procedures for its staff.", None)
    box = box.model_copy(update={"example": "Good practice"})
    report = check(
        answer(stmt(obligation="must", ids=["E4"], quote="establishes standard operating procedures")), [box]
    )
    assert [i.check for i in report.serious] == ["must_cites_only_guidance"]
    info = check(answer(stmt(ids=["E4"], quote="establishes standard operating procedures")), [box])
    assert info.passed


def test_must_is_judged_by_the_passage_its_quote_comes_from():
    box = ev("E4", "The FSP establishes standard operating procedures for its staff.", None)
    box = box.model_copy(update={"example": "Good practice"})
    evidence = [*EVIDENCE, box]
    from_box = stmt(obligation="must", ids=["E4", "E1"], quote="establishes standard operating procedures")
    assert [i.check for i in check(answer(from_box), evidence).serious] == ["must_cites_only_guidance"]
    from_rule = stmt(obligation="must", ids=["E4", "E1"], quote="obtain the approval of its Board")
    assert check(answer(from_rule), evidence).passed


def test_quote_not_in_the_cited_passage_is_serious():
    report = check(answer(stmt(quote="approval of its Board")), [ev("E1", "unrelated text entirely")])
    assert [i.check for i in report.serious] == ["quote_not_found"]


def test_quote_from_a_different_passage_than_cited_is_serious():
    # The quote is real, but it is in E1, and the statement cites E2.
    report = check(answer(stmt(ids=["E2"])), EVIDENCE)
    assert [i.check for i in report.serious] == ["quote_not_found"]


@pytest.mark.parametrize(
    "quote",
    [
        "Obtain the approval  of its BOARD",  # case and spacing
        "shall obtain the ... before implementing e-KYC",  # ellipsis joins fragments
        "approval of its Board.",  # punctuation
    ],
)
def test_quote_matching_ignores_formatting(quote):
    assert quote_found(quote, EVIDENCE[0].text)


def test_quote_must_have_at_least_three_words():
    assert not quote_found("Board", EVIDENCE[0].text)


def test_ellipsis_fragments_of_single_words_do_not_match():
    assert not quote_found("Board ... the ... shall", EVIDENCE[0].text)


def test_ellipsis_fragments_must_appear_in_order():
    assert not quote_found("before implementing e-KYC ... shall obtain the", EVIDENCE[0].text)


def test_the_same_citation_twice_is_kept_once_silently():
    report = check(answer(stmt(ids=["E1", "E1"])), EVIDENCE)
    assert report.answer.statements[0].evidence_ids == ["E1"] and not report.fixes


def test_must_citing_only_guidance_is_serious():
    report = check(answer(stmt(obligation="must", ids=["E2"], quote="may use biometric technology")), EVIDENCE)
    assert [i.check for i in report.serious] == ["must_cites_only_guidance"]


def test_must_citing_an_unmarked_appendix_passage_is_allowed():
    # e-KYC Appendix 2 para 13 (the FAR rule) has no S/G marker but states an obligation.
    report = check(answer(stmt(obligation="must", ids=["E3"], quote="shall notify the Bank")), EVIDENCE)
    assert report.passed


def test_not_covered_with_valid_statements_becomes_partially_answered():
    report = check(answer(stmt(), status="not_covered"), EVIDENCE)
    assert report.answer.status == "partially_answered"


def test_not_covered_without_statements_keeps_the_models_explanation():
    plain = GroundedAnswer(status="not_covered", summary="The documents don't set credit card interest caps.")
    report = check(plain, EVIDENCE)
    assert report.passed and report.answer.summary == plain.summary


def test_finalize_removes_bad_statements_downgrades_and_rewrites_the_summary():
    good = stmt(text="Board approval is required.")
    bad = stmt(text="Banks must use biometrics.", obligation="must", ids=["E2"], quote="may use biometric technology")
    final = finalize(check(answer(good, bad), EVIDENCE))
    assert [s.text for s in final.statements] == ["Board approval is required."]
    assert final.status == "partially_answered"
    # the model's summary may repeat the removed claim, so it is rebuilt from what survived
    assert final.summary == PARTIAL_SUMMARY_PREFIX + "Board approval is required."


def test_finalize_with_nothing_valid_left_refuses():
    final = finalize(check(answer(stmt(quote="words that are nowhere")), EVIDENCE))
    assert final.status == "not_covered" and final.summary == NOT_COVERED_SUMMARY


def test_feedback_names_the_failing_statement():
    report = check(answer(stmt(text="Banks must X", quote="nowhere at all here")), EVIDENCE)
    assert "Banks must X" in regeneration_feedback(report)


LINKED = [
    ev("E1", "G 8.10 As required under paragraph 8.4, a financial institution may use biometric technology.", "G"),
    ev("E2", "S 8.4 A financial institution shall ensure measures are secure and effective."),
]
for item, paragraph in zip(LINKED, ("8.10", "8.4"), strict=True):
    item.paragraph_id = paragraph


def test_answer_skipping_a_passage_its_citation_relies_on_is_incomplete():
    only_810 = stmt(obligation="should_or_may", ids=["E1"], quote="may use biometric technology")
    report = check(answer(only_810), LINKED)
    assert report.passed and not report.complete
    assert "E1 depends on E2" in report.incomplete[0].detail
    assert "E1 depends on E2" in regeneration_feedback(report)


def test_answer_using_both_linked_passages_is_complete():
    both = [
        stmt(obligation="should_or_may", ids=["E1"], quote="may use biometric technology"),
        stmt(obligation="must", ids=["E2"], quote="shall ensure measures are secure"),
    ]
    assert check(answer(*both), LINKED).complete


def test_finalize_never_removes_anything_for_an_incomplete_answer():
    only_810 = stmt(obligation="should_or_may", ids=["E1"], quote="may use biometric technology")
    assert finalize(check(answer(only_810), LINKED)).status == "answered"


# ---------------------------------------------------------------- check 8: rules not yet in force

FLAT_RATE = ev("E4", "S 10.11 A FSP is prohibited from offering personal financing using a flat rate.").model_copy(
    update={"effective_from": date(2027, 1, 1)}
)


FLAT = {"obligation": "must", "ids": ["E4"], "quote": "prohibited from offering personal financing"}


def dated_answer(statement_text: str, summary: str = "Yes, from 1 January 2027.") -> GroundedAnswer:
    return GroundedAnswer(status="answered", summary=summary, statements=[stmt(text=statement_text, **FLAT)])


def test_a_summary_without_the_date_of_a_rule_not_yet_in_force_gets_it_from_code():
    report = check(dated_answer("Flat-rate loans are banned.", "Yes, they are banned."), [FLAT_RATE])
    assert report.passed and report.answer.status == "answered"  # a fix, not a regeneration
    assert report.answer.summary == "This applies from 1 January 2027. Yes, they are banned."
    assert [i.check for i in report.fixes] == ["future_rule_undated"]


def test_a_summary_that_gives_the_month_and_year_is_left_alone():
    for summary in ("Yes, from 1 January 2027.", "Yes, from January 2027.", "Yes, from Jan 2027."):
        assert check(dated_answer("Banned.", summary), [FLAT_RATE]).answer.summary == summary
    wrong_month = check(dated_answer("Banned.", "Yes, from June 2027."), [FLAT_RATE]).answer.summary
    assert wrong_month.startswith("This applies from 1 January 2027.")  # the year alone is not enough


def test_a_rule_already_in_force_needs_no_date():
    report = check(dated_answer("Flat-rate loans are banned.", "Yes."), [FLAT_RATE], today=date(2027, 1, 2))
    assert report.passed and report.answer.summary == "Yes." and not report.fixes


def test_more_than_six_statements_keeps_the_first_six():
    statements = [stmt(text=f"point {n}") for n in range(8)]
    report = check(answer(*statements), EVIDENCE)
    assert [s.text for s in report.answer.statements] == [f"point {n}" for n in range(6)]
    assert [i.check for i in report.fixes] == ["too_many_statements"] and report.passed


# Real wording: FTFC 15.10 names the ombudsman; Credit Card 33.3's "dispute" is a disputed
# transaction, not a complaint route; Complaints Handling 11.11 has none of the words.
FTFC_15_10 = ev(
    "E4",
    "S 15.10 A FSP shall inform financial consumers of the availability of alternative dispute resolution "
    "avenues such as the Ombudsman for Financial Services",
    document="ftfc",
)
CARD_33_3 = ev(
    "E5",
    "S 33.3 Issuer shall not require cardholders to pay the disputed amount or impose any finance or other "
    "charges on such amount during the investigation period, in the event of a dispute over any transaction amount.",
)
COMPLAINTS_11_11 = ev(
    "E6",
    "S 11.11 A FSP shall follow up with the relevant third party on the information or document required at "
    "least once in every 5 working days.",
    document="complaints",
)
ALL = [*EVIDENCE, FTFC_15_10, CARD_33_3, COMPLAINTS_11_11]
COMPLAIN = "If your bank did not follow this rule, you can complain to it."


def test_a_complaint_step_cited_to_an_unrelated_rule_is_dropped():
    report = check(answer(stmt(obligation="must"), stmt(COMPLAIN, "action")), EVIDENCE)
    assert [s.obligation for s in report.answer.statements] == ["must"]
    assert [(i.check, i.statement) for i in report.fixes] == [("complaint_step_unsupported", 1)] and report.passed


@pytest.mark.parametrize(
    "text",
    [
        "You can ESCALATE the matter if your issuer ignores this.",
        "If unresolved, you can take it to FMOS.",
        "You can go to the Ombudsman for Financial Services.",
    ],
)
def test_every_way_of_saying_complain_is_checked(text):
    assert check(answer(stmt(text, "action")), EVIDENCE).answer.statements == []


def test_a_disputed_transaction_is_not_a_complaint_route():
    step = stmt(COMPLAIN, "action", ids=["E5"], quote="in the event of a dispute over any transaction amount")
    report = check(answer(step), ALL)
    assert report.answer.status == "not_covered" and not report.answer.statements


@pytest.mark.parametrize(
    ("ids", "quote"),
    [
        (["E4"], "alternative dispute resolution avenues such as the Ombudsman"),
        (["E1", "E4"], "alternative dispute resolution avenues such as the Ombudsman"),
        (["E6"], "follow up with the relevant third party"),  # any Complaints Handling passage
    ],
)
def test_a_complaint_step_cited_to_a_complaints_passage_is_kept(ids, quote):
    step = stmt(COMPLAIN, "action", ids=ids, quote=quote)
    report = check(answer(step), ALL)
    assert report.answer.statements == [step] and not report.fixes


def test_a_complaint_step_labelled_information_is_checked_too():
    assert check(answer(stmt(COMPLAIN, "information")), EVIDENCE).answer.statements == []


@pytest.mark.parametrize("obligation", ["must", "should_or_may"])
def test_a_rule_with_a_complaint_clause_is_left_to_the_judge(obligation):
    rule = stmt("Your bank must get Board approval, and you can complain if it didn't.", obligation)
    report = check(answer(rule), EVIDENCE)
    assert report.answer.statements == [rule] and not report.fixes
