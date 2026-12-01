"""The UI's local backend (Streamlit Cloud) and the pages themselves.

The backend wraps the same Services the API tests build: real graphs driven by
a scripted LLM, a fake search and an in-memory audit database. The pages run
headless with Streamlit's AppTest against that backend, so a UI change that
breaks a page fails here. No Gemini, Cohere, Qdrant or Postgres needed."""

import uuid
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ui.backend
from app.api.runner import DAILY_LIMIT_MESSAGE
from app.api.views import DOCUMENT_FILES
from app.core.config import settings
from app.db import vector_repository
from tests.fakes import ScriptedLLM
from tests.test_api import ANSWER, REVIEW, Harness, plan
from ui.backend import START_FAILED_MESSAGE
from ui.components import live_label, obligation_groups, verdict
from ui.guide_content import QUESTIONS
from ui.local_backend import STORE_DOWN_MESSAGE, LocalBackend, publish_pdfs

QUESTION = "Can banks use biometric technology?"
PAGES = Path(__file__).resolve().parents[1] / "ui" / "views"


def local(daily_limit=0, answers=1):
    llm = ScriptedLLM(planner=[plan()] * answers, reviewer=[REVIEW] * answers, generator=[ANSWER] * answers)
    harness = Harness(llm, daily_limit=daily_limit)
    return LocalBackend(harness.services), harness


def test_chat_speaks_the_api_event_contract():
    backend, _ = local()
    events = list(backend.chat(QUESTION, "agentic"))
    assert [e["type"] for e in events][0] == "start" and events[-1]["type"] == "answer"
    assert {e["title"] for e in events if e["type"] == "step"} >= {"Plan", "Review", "Write", "Verify"}
    assert events[-1]["turn"]["summary"] == ANSWER.summary


def test_history_is_only_the_visitors_and_replays():
    backend, harness = local()
    mine = list(backend.chat(QUESTION, "agentic"))[0]["conversation_id"]
    harness.audit.ensure_conversation(None, "someone else's question")
    assert [c["id"] for c in backend.conversations([mine])] == [mine]
    assert backend.conversations([]) == []
    assert [t["question"] for t in backend.conversation(mine)] == [QUESTION]


def test_limits_and_outages_become_friendly_errors(monkeypatch):
    backend, _ = local(daily_limit=1)
    list(backend.chat(QUESTION, "agentic"))
    assert list(backend.chat(QUESTION, "agentic")) == [{"type": "error", "message": DAILY_LIMIT_MESSAGE}]

    backend, harness = local()

    def down(*args):
        raise ConnectionError("neon unreachable")

    monkeypatch.setattr(harness.audit, "ensure_conversation", down)
    assert list(backend.chat(QUESTION, "agentic")) == [{"type": "error", "message": STORE_DOWN_MESSAGE}]


def test_feedback_and_pdf_links():
    backend, _ = local()
    turn_id = list(backend.chat(QUESTION, "agentic"))[-1]["turn"]["turn_id"]
    assert backend.feedback(turn_id, 1) and not backend.feedback(str(uuid.uuid4()), 1)
    assert backend.pdf_link("/documents/card.pdf#page=8") == "/app/static/credit_card_and_credit_card-i_PD.pdf#page=8"
    assert backend.pdf_link("/documents/rrf.pdf") == "/app/static/pd-rrf-mar2026.pdf"


def test_pdfs_are_published_once(tmp_path):
    source, static = tmp_path / "pdfs", tmp_path / "static"
    source.mkdir()
    for name in DOCUMENT_FILES.values():
        (source / name).write_bytes(b"%PDF-1.7 " + name.encode())
    publish_pdfs(source, static)
    first = (static / "pd-pf-sep25.pdf").stat().st_mtime_ns
    publish_pdfs(source, static)
    assert len(list(static.iterdir())) == 6 and (static / "pd-pf-sep25.pdf").stat().st_mtime_ns == first


def use_backend(monkeypatch, backend):
    """Point the pages at this backend, with no per-visitor limit unless a test sets one
    (whatever the developer's .env says)."""
    monkeypatch.setattr(ui.backend, "backend", lambda: backend)
    monkeypatch.setattr(settings, "questions_per_session", 0)


@pytest.fixture
def pages(monkeypatch):
    backend, _ = local(answers=3)
    use_backend(monkeypatch, backend)
    return backend


def test_the_ask_page_answers_a_question(pages):
    app = AppTest.from_file(PAGES / "chat.py", default_timeout=30).run()
    assert not app.exception and app.title[0].value == "What happened with your bank?"
    app.chat_input[0].set_value(QUESTION).run()
    assert not app.exception
    shown = " ".join(m.value for m in app.markdown)
    assert "Banks must verify identity with biometric technology." in shown  # the summary after its verdict
    assert ":green-badge[Yes]" in shown  # "Yes: ..." became a chip
    assert ANSWER.statements[0].text in shown and "Your bank must" in shown  # obligations in their own card
    assert any("Answered by fake-planner + fake-reviewer + fake-generator" in c.value for c in app.caption)


def test_the_sidebar_lists_recent_chats_by_title(pages):
    app = AppTest.from_file(PAGES.parent / "app.py", default_timeout=30).run()
    assert not app.exception and [b.label for b in app.sidebar.button][:1] == ["New chat"]
    app.chat_input[0].set_value(QUESTION).run()
    assert not app.exception
    assert "Recents" in [c.value for c in app.sidebar.caption]
    assert "Can banks use biometric technology" in [b.label for b in app.sidebar.button]


def test_an_example_question_is_asked_once(pages):
    app = AppTest.from_file(PAGES / "chat.py", default_timeout=30).run()
    app.button(key="example_0").click().run()
    assert not app.exception and len(app.session_state.turns) == 1
    app.run()  # a rerun must not ask it again
    assert len(app.session_state.turns) == 1


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        ("Yes, from 1 January 2027: banks must not.", ("Yes", "From 1 January 2027: banks must not.")),
        ("Possibly: it depends on why.", ("Possibly", "It depends on why.")),
        ("No. Your bank cannot.", ("No", "Your bank cannot.")),
        ("No later than 14 days, your bank must reply.", (None, "No later than 14 days, your bank must reply.")),
        ("No-one can make you pay.", (None, "No-one can make you pay.")),
        ("Not yet in force: from 2027.", (None, "Not yet in force: from 2027.")),
        ("It depends on whether you approved it.", (None, "It depends on whether you approved it.")),
        ("Yes.", (None, "Yes.")),  # nothing after the verdict: the summary stays as it is
    ],
)
def test_a_verdict_chip_needs_punctuation_after_it(summary, expected):
    assert verdict({"summary": summary, "statements": [{}], "outcome": "answer"}) == expected


def test_a_refusal_shows_no_verdict_chip():
    assert verdict({"summary": "No: outside the documents.", "statements": [], "outcome": "out_of_scope"})[0] is None


def suggesting(monkeypatch, suggestions):
    answer = ANSWER.model_copy(update={"suggested_questions": suggestions})
    llm = ScriptedLLM(planner=[plan()] * 3, reviewer=[REVIEW] * 3, generator=[answer] * 3)
    backend = LocalBackend(Harness(llm).services)
    use_backend(monkeypatch, backend)


def test_a_suggested_question_is_asked_in_the_same_chat(monkeypatch):
    suggesting(monkeypatch, ["What about insurers?"])
    app = AppTest.from_file(PAGES / "chat.py", default_timeout=30).run()
    app.chat_input[0].set_value(QUESTION).run()
    conversation = app.session_state.conversation_id
    [button] = [b for b in app.button if b.label == "What about insurers?"]
    button.click().run()
    assert not app.exception and len(app.session_state.turns) == 2
    assert app.session_state.conversation_id == conversation
    assert app.session_state.turns[-1]["question"] == "What about insurers?"


def test_new_chat_clears_the_conversation(pages):
    app = AppTest.from_file(PAGES.parent / "app.py", default_timeout=30).run()
    app.chat_input[0].set_value(QUESTION).run()
    assert len(app.session_state.turns) == 1
    [new_chat] = [b for b in app.sidebar.button if b.label == "New chat"]
    new_chat.click().run()
    assert not app.exception and app.session_state.turns == [] and app.session_state.conversation_id is None


def test_the_compare_page_offers_no_suggestions_and_stays_out_of_recents(monkeypatch):
    suggesting(monkeypatch, ["What about insurers?"])
    app = AppTest.from_file(PAGES / "compare.py", default_timeout=30).run()
    app.text_input[0].set_value(QUESTION)
    app.button[0].click().run()
    assert not app.exception
    assert not [b for b in app.button if b.label == "What about insurers?"]
    assert "my_conversations" not in app.session_state  # Compare's runs never reach Recents


def test_the_compare_page_answers_in_both_modes(pages):
    app = AppTest.from_file(PAGES / "compare.py", default_timeout=30).run()
    app.text_input[0].set_value(QUESTION)
    app.button[0].click().run()
    assert not app.exception
    results = app.session_state.compare_results
    assert results["traditional"]["mode"] == "traditional" and results["agentic"]["mode"] == "agentic"


def test_the_compare_page_explains_a_refusal(monkeypatch):
    use_backend(monkeypatch, local(daily_limit=1, answers=3)[0])
    app = AppTest.from_file(PAGES / "compare.py", default_timeout=30).run()
    app.text_input[0].set_value(QUESTION)
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state.compare_results["traditional"] is not None  # the first question fit the limit
    assert DAILY_LIMIT_MESSAGE in [e.value for e in app.error]  # the second one says why, after the rerun


def test_the_visitor_limit_is_explained(pages, monkeypatch):
    monkeypatch.setattr(settings, "questions_per_session", 1)
    app = AppTest.from_file(PAGES / "chat.py", default_timeout=30).run()
    app.chat_input[0].set_value(QUESTION).run()
    app.chat_input[0].set_value("And for insurers?").run()
    assert not app.exception and len(app.session_state.turns) == 1
    assert any("used this demo's questions" in i.value for i in app.info)


def test_a_backend_that_cannot_start_shows_a_message(monkeypatch):
    def unreachable():
        raise ConnectionError("qdrant cloud unreachable")

    monkeypatch.setattr(ui.backend, "_build", unreachable)
    app = AppTest.from_file(PAGES / "chat.py", default_timeout=30).run()
    assert not app.exception and [e.value for e in app.error] == [START_FAILED_MESSAGE]


def test_qdrant_cloud_gets_the_api_key(monkeypatch):
    seen = {}
    monkeypatch.setattr(vector_repository, "QdrantClient", lambda **kwargs: seen.update(kwargs))
    monkeypatch.setattr(settings, "qdrant_url", "https://cluster.cloud.qdrant.io:6333")
    monkeypatch.setattr(settings, "qdrant_api_key", "key")
    vector_repository.connect_qdrant()
    assert seen == {"url": "https://cluster.cloud.qdrant.io:6333", "api_key": "key"}
    monkeypatch.setattr(settings, "qdrant_api_key", "")
    vector_repository.connect_qdrant()
    assert seen["api_key"] is None  # the local container has no auth


@pytest.mark.parametrize("page", ["evaluation.py", "about.py", "guide.py"])
def test_the_reading_pages_render(page):
    app = AppTest.from_file(PAGES / page, default_timeout=30).run()
    assert not app.exception


def test_a_guide_question_is_asked_on_the_ask_page(pages):
    app = AppTest.from_file(PAGES.parent / "app.py", default_timeout=30).run()
    app.switch_page("views/guide.py").run()
    assert not app.exception and app.title[0].value == "Guide"
    app.button(key="ask-Scams-0").click().run()
    assert not app.exception
    [turn] = app.session_state.turns
    assert turn["question"].startswith("I clicked a link in an SMS and RM3,000 left my account.")


# ---------------------------------------------------------------- the guide and the answer layout


def test_the_guide_doc_lists_every_question_on_the_guide_page():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "policy_guide.md").read_text(encoding="utf-8")
    missing = [q.question for s in QUESTIONS.values() for q in s.questions if q.question not in doc]
    assert missing == []


def test_statements_are_grouped_must_then_action_then_may_then_good_to_know():
    statements = [
        {"obligation": "information", "text": "i"},
        {"obligation": "must", "text": "m"},
        {"obligation": "should_or_may", "text": "s"},
        {"obligation": "action", "text": "a"},
        {"obligation": "obsolete", "text": "o"},  # an old stored turn: shown, not dropped
    ]
    groups = obligation_groups(statements)
    assert [o for o, _ in groups] == ["must", "action", "should_or_may", "information"]
    assert [s["text"] for s in groups[-1][1]] == ["i", "o"]
    assert obligation_groups([{"obligation": "must", "text": "m"}]) == [("must", [{"obligation": "must", "text": "m"}])]


def test_the_live_label_keeps_the_last_line_for_a_step_without_lines():
    assert live_label({"lines": ["Reviewed evidence: enough"]}, "Looking up") == "Reviewed evidence: enough"
    assert live_label({"lines": []}, "Citations verified") == "Citations verified"  # finish


def test_an_answer_shows_the_customer_groups_and_date_and_product_badges(pages):
    future = {
        "id": "E1",
        "label": "Personal Financing PD 10.11 (S)",
        "citation": "Personal Financing Policy Document, para 10.11 (S), p. 9",
        "pdf_url": "/documents/pf.pdf#page=9",
        "provision": "S",
        "not_in_force_until": "1 January 2027",
        "snippet": "S 10.11 A FSP is prohibited ...",
    }
    islamic = future | {"id": "E2", "not_in_force_until": None, "applies_to": "Islamic credit cards (credit card-i)"}
    turn = {
        "turn_id": "t",
        "outcome": "answer",
        "status": "answered",
        "summary": "Yes, from 2027.",
        "statements": [
            {"obligation": "action", "text": "You can complain.", "topic": "next", "sources": []},
            {"obligation": "must", "text": "From 1 January 2027, no flat rate.", "topic": "rate", "sources": ["E1"]},
            {"obligation": "must", "text": "For credit card-i, a cap.", "topic": "cap", "sources": ["E2"]},
        ],
        "sources": [future, islamic],
        "notes": [],
        "steps": [],
        "verified": True,
        "mode": "agentic",
        "models": [],
        "llm_calls": 1,
        "input_tokens": 1,
        "output_tokens": 1,
        "latency_ms": 1,
        "disclaimer": "Not legal advice.",
    }

    def page(turn):
        from ui.components import render_turn

        class Links:
            def pdf_link(self, url):
                return url

        render_turn(turn, backend=Links())

    app = AppTest.from_function(page, args=(turn,), default_timeout=30).run()
    assert not app.exception
    blocks = [m.value for m in app.markdown]
    must = next(i for i, b in enumerate(blocks) if "Your bank must" in b)
    action = next(i for i, b in enumerate(blocks) if "What you can do now" in b)
    assert must < action
    assert ":orange-badge[From 1 January 2027]" in blocks[must]
    assert ":violet-badge[Islamic credit cards (credit card-i) only]" in blocks[must]


def test_guide_questions_about_the_agent_are_asked_in_agentic_mode(pages):
    app = AppTest.from_file(PAGES.parent / "app.py", default_timeout=30).run()
    app.session_state.mode_label = "Traditional"
    app.chat_input[0].set_value(QUESTION).run()  # an existing conversation, in traditional mode
    app.switch_page("views/guide.py").run()
    app.button(key="ask-What the agent adds-1").click().run()
    assert not app.exception
    [turn] = app.session_state.turns  # a new conversation with just this question
    assert turn["question"] == "What does paragraph 9.1 say?" and turn["mode"] == "agentic"
