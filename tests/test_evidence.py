"""Evidence labelling, merging across searches, and the prompt blocks."""

from datetime import date

import pytest

from app.agent.evidence import cross_reference_ids, format_evidence, merge_evidence, to_evidence
from app.agent.prompts import generator_messages
from tests.fakes import candidate, payload

A = candidate("a", payload("8.4", "S 8.4 shall obtain approval"))
B = candidate("b", payload("8.10", "G 8.10 may use biometrics", provision="G"))
C = candidate("c", payload("13", "13. Where FAR exceeds 5%", provision=None))


TODAY = date(2026, 10, 27)


def labelled(*candidates, source="search"):
    return merge_evidence([], to_evidence(candidates, source, "q"))


def test_labels_are_sequential_and_carry_the_metadata():
    evidence = labelled(A, B)
    assert [e.id for e in evidence] == ["E1", "E2"]
    assert evidence[1].provision == "G" and evidence[1].citation == "card para 8.10 (G), p. 6"


def test_new_passages_get_the_next_labels_and_duplicates_are_skipped():
    merged = merge_evidence(labelled(A, B), to_evidence([B, C], "lookup", "13"))
    assert [(e.id, e.chunk_id) for e in merged] == [("E1", "a"), ("E2", "b"), ("E3", "c")]
    assert merged[2].source == "lookup"


def test_none_resets_the_evidence_for_a_new_turn():
    assert merge_evidence(labelled(A), None) == []


def test_an_example_box_loses_the_s_marker_of_the_paragraph_it_illustrates():
    box = payload("14.4", "The FSP establishes standard operating procedures", "ftfc")
    box |= {
        "tags": ["callout"],
        "section_path": ["PART B", "Principle 5", "Good practice"],
        "citation": "Fair Treatment of Financial Consumers Policy Document, para 14.4 (S), Good practice, p. 15",
    }
    [example] = labelled(candidate("box", box))
    assert example.provision is None and example.example == "Good practice"
    assert example.citation == "Fair Treatment of Financial Consumers Policy Document, para 14.4, Good practice, p. 15"
    assert "Example box (Good practice): an illustration, not a requirement" in format_evidence([example], TODAY)
    [rule] = labelled(A)
    assert rule.provision == "S" and rule.example is None and "Example box" not in format_evidence([rule], TODAY)


def box_payload(pid: str, provision: str, path: list[str]) -> dict:
    box = payload(pid, "The FSP carries out periodic customer surveys", "ftfc", provision)
    return box | {
        "tags": ["callout"],
        "section_path": path,
        "citation": f"FTFC, para {pid} ({provision}), Poor practice, p. 3",
    }


def test_a_g_box_loses_its_marker_and_a_box_without_a_title_stays_as_stored():
    [g_box] = labelled(candidate("g", box_payload("16.10", "G", ["16 Vulnerable consumers", "Poor practice"])))
    assert g_box.provision is None and g_box.citation == "FTFC, para 16.10, Poor practice, p. 3"
    [untitled] = labelled(candidate("u", box_payload("16.10", "G", [])))
    assert untitled.example is None and untitled.provision == "G"


def test_a_cross_reference_points_at_the_rule_not_at_its_example_box():
    e166 = candidate("166", payload("16.6", "G 16.6 In relation to paragraphs 16.2 and 16.5, examples", "ftfc", "G"))
    box = candidate("box", box_payload("16.2", "S", ["16 Vulnerable consumers", "Good practices"]))
    rule = candidate("162", payload("16.2", "S 16.2 A FSP must assess the needs of vulnerable consumers", "ftfc"))
    assert "Cross-reference" not in format_evidence(labelled(e166, box), TODAY)
    assert "Cross-reference: E3 (para 16.2)" in format_evidence(labelled(e166, box, rule), TODAY)


def test_the_generator_is_told_how_to_write_an_example_box():
    system = generator_messages("q", labelled(A), TODAY)[0].content
    assert 'A passage noted "Example box" is an illustration' in system and 'never as "must"' in system


def test_footnotes_are_part_of_the_passage():
    data = payload("5.2", "5.2 text") | {"footnotes": ["[1] a footnote"]}
    assert labelled(candidate("f", data))[0].text == "5.2 text\n[1] a footnote"


def test_passages_are_fenced_and_labelled_in_the_prompt():
    block = format_evidence(labelled(A), TODAY)
    assert block.startswith("[E1] card para 8.4 (S), p. 6\n") and '"""' in block


def test_generator_prompt_includes_the_feedback():
    evidence = labelled(A)
    system, user = generator_messages("Q?", evidence, TODAY, feedback="fix the quote")
    assert user.content.endswith("fix the quote")
    assert "Today" not in user.content  # the cache key changes only when a rule comes into force
    assert "DATA" in system.content  # the prompt-injection rule is always present


def test_a_passage_referring_to_another_given_passage_says_so():
    e810 = candidate("e810", payload("8.10", "G 8.10 as required under paragraph 8.4 of this policy", provision="G"))
    e84 = candidate("e84", payload("8.4", "S 8.4 shall ensure measures are secure"))
    ftfc84 = candidate("f84", payload("8.4", "S 8.4 fair treatment", doc="ftfc"))
    block = format_evidence(labelled(e810, e84, ftfc84), TODAY)
    assert "[E1] card para 8.10 (G), p. 6\nCross-reference: E2 (para 8.4)\n" in block  # same document only
    assert "Cross-reference" not in block.split("[E2]")[1]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("G 8.10 as required under paragraph 8.4 of this policy document", {"8.4"}),
        ("S 8.16 In relation to paragraph 8.13 (ii), where the authorised person", {"8.13"}),
        ("in relation to paragraphs 14A.9.4, 14A.9.5 and 14A.9.6, institutions", {"14A.9.4", "14A.9.5", "14A.9.6"}),
        ("S 10.1 Subject to paragraphs 8.1 to 8.3, where a licensed person", {"8.1", "8.3"}),
        ("as specified under paragraph 6.2 of the AML/CFT/CPF and TFS for FIs policy document", set()),
        ("as required under paragraph 6.2 of the AML/CFT policy document", set()),  # another document
        ("G 8.26 Notwithstanding paragraphs 8.19 to 8.21, a financial institution may", set()),  # a mention
    ],
)
def test_cross_reference_ids(text, expected):
    assert cross_reference_ids(text) == expected


def test_code_notes_which_product_a_passage_is_for_and_when_it_starts():
    islamic = payload("20.4", "S 20.4 The late payment charge shall be the lower of 1% or RM100.")
    islamic |= {"applies_to": "Islamic credit cards (credit card-i)", "effective_from": "2025-12-19"}
    future = payload("10.11", "S 10.11 A FSP is prohibited from flat rate.", "pf") | {"effective_from": "2027-01-01"}
    note = payload("9.14", "S 9.14 within sixty (60) calendar days", "rrf") | {"effective_note": "From 2028, 30 days."}
    block = format_evidence(
        labelled(candidate("i", islamic), candidate("f", future), candidate("n", note)), date(2026, 10, 27)
    )
    assert "Applies to: Islamic credit cards (credit card-i) only" in block
    assert "Not yet in force: takes effect on 1 January 2027" in block
    assert block.count("Not yet in force") == 1  # 20.4 has been in force since 2025
    assert "Date note: From 2028, 30 days." in block
