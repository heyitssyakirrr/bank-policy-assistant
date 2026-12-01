"""API tests: every route, with the real graphs driven by a scripted LLM and a
fake search, and the audit tables in an in-memory SQLite database. No
Gemini, Cohere, Qdrant or Postgres needed."""

import gzip
import json
import logging
import re
import uuid
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.agent.checkpoint import state_serializer
from app.agent.graph import build_agentic_graph
from app.agent.schemas import EvidenceReview, GroundedAnswer, QueryPlan, SearchRequest, Statement
from app.agent.state import AgentContext
from app.agent.traditional import build_traditional_graph
from app.api.deps import Services
from app.api.routes.health import readiness
from app.api.runner import TurnRunner, index_version, quota_day_start
from app.api.views import source_view
from app.core.config import settings
from app.core.documents import COMPLAINT_DOCUMENTS, policy_documents
from app.core.logging import RequestIdFilter
from app.db.audit_repository import AuditRepository
from app.db.models import Base
from app.db.session import make_session_factory
from app.main import create_app
from tests.fakes import FakeSearch, ScriptedLLM, payload

CORPUS = {"e84": payload("8.4", "S 8.4 A financial institution shall verify identity using biometric technology")}


def plan(question="Can banks use biometric technology?"):
    return QueryPlan(
        route="search",
        standalone_question=question,
        searches=[SearchRequest(query="technology")],
        reasoning="One topic, one search.",
    )


REVIEW = EvidenceReview(relevant_evidence=["E1"], is_sufficient=True)
ANSWER = GroundedAnswer(
    status="answered",
    summary="Yes: banks must verify identity with biometric technology.",
    statements=[
        Statement(
            text="Banks must verify identity using biometric technology.",
            obligation="must",
            evidence_ids=["E1"],
            quote="shall verify identity using biometric technology",
            topic="biometrics",
        )
    ],
)


class Harness:
    def __init__(self, llm, graphs=None, daily_limit=0):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.audit = AuditRepository(make_session_factory(engine))
        self.llm = llm
        saver = InMemorySaver(serde=state_serializer())
        graphs = graphs or {"agentic": build_agentic_graph(saver), "traditional": build_traditional_graph(saver)}
        context = AgentContext(llm=llm, search=FakeSearch(CORPUS))
        runner = TurnRunner(graphs, context, self.audit, "test-index", daily_limit=daily_limit)
        self.services = Services(runner=runner, audit=self.audit, health=lambda: {"status": "ok"})
        self.client = TestClient(create_app(self.services))

    def chat(self, question, **body):
        response = self.client.post("/chat", json={"question": question, **body})
        assert response.status_code == 200 and response.headers["content-type"].startswith("text/event-stream")
        return [json.loads(block.split("data: ", 1)[1]) for block in response.text.strip().split("\n\n")]


@pytest.fixture
def harness():
    return Harness(ScriptedLLM(planner=[plan()], reviewer=[REVIEW], generator=[ANSWER]))


def test_chat_streams_start_steps_then_the_answer(harness):
    events = harness.chat("Can banks use biometric technology?")
    types = [e["type"] for e in events]
    assert types[0] == "start" and types[-1] == "answer" and set(types[1:-1]) == {"step"}
    assert [e["node"] for e in events if e["type"] == "step"][:2] == ["understand_question", "search_policies"]

    turn = events[-1]["turn"]
    assert turn["status"] == "answered" and turn["verified"]
    assert turn["statements"][0]["sources"] == ["E1"]
    assert turn["sources"][0]["pdf_url"] == "/documents/card.pdf#page=6" and turn["sources"][0]["provision"] == "S"
    assert turn["llm_calls"] == 3 and ["Citations verified"] in [s["lines"] for s in turn["steps"]]


def test_every_turn_and_step_is_written_to_the_audit_log(harness):
    events = harness.chat("Can banks use biometric technology?")
    conversation_id = uuid.UUID(events[0]["conversation_id"])
    [turn] = harness.audit.conversation_turns(conversation_id)
    assert turn.prompt_version and turn.index_version == "test-index" and turn.models
    assert turn.evidence[0]["chunk_id"] == "e84" and turn.plan["route"] == "search"
    steps = [e for e in events if e["type"] == "step"]
    assert [e.node for e in harness.audit.turn_events([turn.id])[turn.id]] == [e["node"] for e in steps]


def test_a_follow_up_works_across_two_requests():
    llm = ScriptedLLM(
        planner=[plan(), plan("Can takaful operators use biometric technology?")],
        reviewer=[REVIEW, REVIEW],
        generator=[ANSWER, ANSWER],
    )
    harness = Harness(llm)
    first = harness.chat("Can banks use biometric technology?")
    conversation_id = first[0]["conversation_id"]
    second = harness.chat("what about takaful operators?", conversation_id=conversation_id)
    assert second[0]["conversation_id"] == conversation_id
    second_planner_prompt = [messages for role, messages in llm.calls if role == "planner"][1][-1].content
    assert "User: Can banks use biometric technology?" in second_planner_prompt
    assert second[-1]["turn"]["standalone_question"] == "Can takaful operators use biometric technology?"
    assert len(harness.audit.conversation_turns(uuid.UUID(conversation_id))) == 2


def test_pii_is_masked_before_the_llm_and_the_audit_log(harness):
    events = harness.chat("Customer 900101-14-5678 wants biometric technology onboarding")
    assert events[0]["pii_masked"] == ["NRIC"]
    prompts = " ".join(str(m.content) for _, messages in harness.llm.calls for m in messages)
    assert "900101" not in prompts and "[NRIC]" in prompts
    [turn] = harness.audit.conversation_turns(uuid.UUID(events[0]["conversation_id"]))
    assert "900101" not in turn.question and turn.pii_masked == ["NRIC"]


def test_a_failing_graph_reports_an_error_and_is_still_audited():
    class Broken:
        def stream(self, *args, **kwargs):
            raise RuntimeError("qdrant down")
            yield  # pragma: no cover

    harness = Harness(ScriptedLLM(), graphs={"agentic": Broken(), "traditional": Broken()})
    events = harness.chat("anything")
    assert [e["type"] for e in events] == ["start", "error"]
    [turn] = harness.audit.conversation_turns(uuid.UUID(events[0]["conversation_id"]))
    assert turn.status == "error" and "qdrant down" in turn.error


def test_conversations_can_be_limited_to_one_visitors(harness):
    mine = harness.chat("Can banks use biometric technology?")[0]["conversation_id"]
    harness.audit.ensure_conversation(None, "someone else's question")
    listed = harness.client.get("/conversations", params={"ids": [mine]}).json()
    assert [c["id"] for c in listed] == [mine]
    assert len(harness.client.get("/conversations").json()) == 2


def test_the_daily_limit_refuses_further_questions_with_429():
    harness = Harness(ScriptedLLM(planner=[plan()], reviewer=[REVIEW], generator=[ANSWER]), daily_limit=1)
    assert harness.chat("Can banks use biometric technology?")[-1]["type"] == "answer"
    refused = harness.client.post("/chat", json={"question": "And takaful operators?"})
    assert refused.status_code == 429 and "3 pm Malaysia time" in refused.json()["detail"]


@pytest.mark.parametrize(
    ("now", "day_start"),
    [
        # summer time: midnight Pacific = 07:00 UTC = 3 pm Malaysia
        (datetime(2026, 10, 26, 8, 30, tzinfo=UTC), datetime(2026, 10, 26, 7, 0, tzinfo=UTC)),  # after the reset
        (datetime(2026, 10, 26, 6, 59, tzinfo=UTC), datetime(2026, 10, 25, 7, 0, tzinfo=UTC)),  # before it
        (datetime(2026, 10, 26, 7, 0, tzinfo=UTC), datetime(2026, 10, 26, 7, 0, tzinfo=UTC)),  # exactly at it
        # winter time (from 1 Nov): midnight Pacific = 08:00 UTC = 4 pm Malaysia
        (datetime(2026, 11, 3, 7, 30, tzinfo=UTC), datetime(2026, 11, 2, 8, 0, tzinfo=UTC)),
    ],
)
def test_the_quota_day_starts_at_midnight_pacific(now, day_start):
    assert quota_day_start(now, "America/Los_Angeles") == day_start


def test_conversations_are_listed_and_replayed(harness):
    events = harness.chat("Can banks use biometric technology?")
    conversation_id = events[0]["conversation_id"]
    listed = harness.client.get("/conversations").json()
    assert listed[0]["id"] == conversation_id
    assert listed[0]["title"] == "Can banks use biometric technology"  # no planner title: the question's first words
    [turn] = harness.client.get(f"/conversations/{conversation_id}").json()
    assert turn["summary"] == ANSWER.summary
    assert [s["title"] for s in turn["steps"]] == ["Plan", "Search", "Review", "Write", "Verify"]
    assert harness.client.get(f"/conversations/{uuid.uuid4()}").status_code == 404


def test_the_planners_short_title_names_the_conversation_after_its_first_turn():
    titled = plan().model_copy(update={"chat_title": "Biometric checks at banks"})
    follow_up = plan("And for insurers?").model_copy(update={"chat_title": "Insurers too"})
    harness = Harness(ScriptedLLM(planner=[titled, follow_up], reviewer=[REVIEW] * 2, generator=[ANSWER] * 2))
    conversation_id = harness.chat("Can banks use biometric technology?")[0]["conversation_id"]
    harness.chat("And for insurers?", conversation_id=conversation_id)
    assert harness.client.get("/conversations").json()[0]["title"] == "Biometric checks at banks"  # kept


def test_a_greeting_leaves_the_chat_to_be_named_by_its_first_answer():
    hello = QueryPlan(route="small_talk", standalone_question="hi", reasoning="A greeting.", chat_title="Greeting")
    titled = plan().model_copy(update={"chat_title": "Biometric checks at banks"})
    harness = Harness(ScriptedLLM(planner=[hello, titled], reviewer=[REVIEW], generator=[ANSWER]))
    conversation_id = harness.chat("hi")[0]["conversation_id"]
    assert harness.client.get("/conversations").json()[0]["title"] == "hi"  # not "Greeting"
    harness.chat("Can banks use biometric technology?", conversation_id=conversation_id)
    assert harness.client.get("/conversations").json()[0]["title"] == "Biometric checks at banks"


def test_feedback_is_saved_for_a_real_turn_only(harness):
    turn_id = harness.chat("Can banks use biometric technology?")[0]["turn_id"]
    assert harness.client.post(f"/turns/{turn_id}/feedback", json={"rating": 1}).status_code == 204
    assert harness.client.post(f"/turns/{uuid.uuid4()}/feedback", json={"rating": -1}).status_code == 404
    assert harness.client.post(f"/turns/{turn_id}/feedback", json={"rating": 5}).status_code == 422


def test_documents_are_listed_and_served(harness):
    codes = [d["code"] for d in harness.client.get("/documents").json()]
    assert codes == ["card", "pf", "rrf", "ebanking", "complaints", "ftfc"]  # the manifest's order
    pdf = harness.client.get("/documents/card.pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert harness.client.get("/documents/other.pdf").status_code == 404


def test_requests_are_validated_and_tagged(harness):
    assert harness.client.post("/chat", json={"question": ""}).status_code == 422
    assert harness.client.post("/chat", json={"question": "q", "mode": "react"}).status_code == 422
    response = harness.client.get("/health")
    assert response.json() == {"status": "ok"} and len(response.headers["x-request-id"]) == 8


def start_and_stream(harness, question, mode="agentic", conversation_id=None):
    runner = harness.client.app.state.services.runner
    start = runner.start(question, conversation_id)
    return start, runner.stream(start, mode)


def test_a_client_leaving_mid_stream_is_still_audited(harness):
    start, events = start_and_stream(harness, "Can banks use biometric technology?")
    assert next(events)["type"] == "start" and next(events)["node"] == "understand_question"
    events.close()  # what Starlette does when the browser disconnects
    [turn] = harness.audit.conversation_turns(start.conversation_id)
    assert turn.status == "cancelled" and turn.error == "client disconnected" and turn.llm_calls == 1
    assert [e.node for e in harness.audit.turn_events([turn.id])[turn.id]] == ["understand_question"]


def test_a_client_leaving_right_after_start_is_audited_with_no_answer(harness):
    harness.chat("Can banks use biometric technology?")  # a previous turn in the thread
    runner = harness.services.runner
    conversation_id = harness.audit.list_conversations()[0].id
    start = runner.start("And takaful operators?", conversation_id)
    events = runner.stream(start, "agentic")
    assert next(events)["type"] == "start"
    events.close()  # the client left before any step
    turn = harness.audit.conversation_turns(conversation_id)[-1]
    assert turn.status == "cancelled" and turn.answer == {} and turn.llm_calls == 0  # not the previous turn's


def test_an_audit_write_failure_still_delivers_the_answer(harness, monkeypatch):
    def broken(*args):
        raise RuntimeError("postgres hiccup")

    monkeypatch.setattr(harness.audit, "record_turn", broken)
    events = harness.chat("Can banks use biometric technology?")
    assert events[-1]["type"] == "answer"
    assert "could not be saved" in events[-1]["turn"]["notes"][-1]


def test_traditional_mode_runs_through_the_api():
    harness = Harness(ScriptedLLM(generator=[ANSWER]))
    events = harness.chat("biometric technology", mode="traditional")
    nodes = [e["node"] for e in events if e["type"] == "step"]
    assert nodes == ["retrieve", "generate_answer", "verify_answer", "finish"]
    assert events[-1]["turn"]["mode"] == "traditional" and events[-1]["turn"]["llm_calls"] == 1


def test_the_two_modes_keep_separate_memory_in_one_conversation():
    llm = ScriptedLLM(planner=[plan(), plan()], reviewer=[REVIEW, REVIEW], generator=[ANSWER, ANSWER, ANSWER])
    harness = Harness(llm)
    conversation_id = harness.chat("Can banks use biometric technology?")[0]["conversation_id"]
    harness.chat("biometric technology", mode="traditional", conversation_id=conversation_id)
    harness.chat("and takaful operators?", conversation_id=conversation_id)
    last_planner_prompt = [messages for role, messages in llm.calls if role == "planner"][-1][-1].content
    assert last_planner_prompt.count("User:") == 1  # only the agentic thread's earlier question


def test_a_second_question_while_one_runs_is_refused(harness):
    start, first = start_and_stream(harness, "Can banks use biometric technology?")
    next(first)
    runner = harness.client.app.state.services.runner
    second = list(runner.stream(start, "agentic"))
    assert second[0]["type"] == "error" and "already being answered" in second[0]["message"]
    first.close()


def test_log_lines_during_a_turn_carry_its_ids(harness, caplog):
    caplog.set_level("INFO")
    start, events = start_and_stream(harness, "Can banks use biometric technology?")
    caplog.handler.addFilter(RequestIdFilter())
    for _ in events:
        logging.getLogger("app.test").info("inside the turn")
    assert {r.turn_id for r in caplog.records if r.name == "app.test"} == {str(start.turn_id)[:8]}


def test_readiness_reports_degraded_without_spending_quota():
    def qdrant_down():
        raise ConnectionError("qdrant")

    report = readiness(qdrant_down, lambda: True, "abc123")
    assert report["status"] == "degraded" and report["qdrant"]["points"] is None
    assert readiness(lambda: 1219, lambda: True, "abc123")["status"] == "ok"
    assert set(report["keys"]) == {"deepseek", "gemini", "cohere"}
    assert all(isinstance(v, bool) for v in report["keys"].values())


def test_index_version_hashes_the_chunks_or_their_gzip(tmp_path):
    plain = tmp_path / "chunks.jsonl"
    plain.write_bytes(b'{"chunk": 1}\n')
    zipped = tmp_path / "zipped" / "chunks.jsonl"
    zipped.parent.mkdir()
    with gzip.open(zipped.with_suffix(".jsonl.gz"), "wb") as handle:
        handle.write(b'{"chunk": 1}\n')
    assert index_version(plain) == index_version(zipped) != "unknown"
    assert index_version(tmp_path / "missing.jsonl") == "unknown"


@pytest.mark.parametrize(
    ("evidence", "label"),
    [
        ({"document": "card", "scope": "main", "paragraph_id": "13.3", "provision": "S"}, "Credit Card PD 13.3 (S)"),
        ({"document": "ftfc", "scope": "Appendix 4", "paragraph_id": "9", "provision": None}, "FTFC PD App. 4 para 9"),
        (
            {"document": "complaints", "scope": "Appendix II", "paragraph_id": None, "provision": None},
            ("Complaints Handling PD App. II para table"),
        ),
        (
            {
                "document": "ftfc",
                "scope": "main",
                "paragraph_id": "14.4",
                "provision": None,
                "example": "Good practice",
            },
            "FTFC PD 14.4, good practice",
        ),
    ],
)
def test_source_labels_are_short_and_unambiguous(evidence, label):
    full = evidence | {"id": "E1", "citation": "c", "text": "t", "page": 3}
    assert source_view(full).label == label


def test_a_source_says_until_when_its_rule_is_not_in_force_and_which_product_it_is_for():
    base = {"id": "E1", "document": "pf", "scope": "main", "paragraph_id": "10.11", "provision": "S"}
    base |= {"citation": "c", "text": "t", "page": 9}
    today = date(2026, 10, 27)
    assert source_view(base | {"effective_from": "2027-01-01"}, today).not_in_force_until == "1 January 2027"
    assert source_view(base | {"effective_from": date(2027, 1, 1)}, today).not_in_force_until == "1 January 2027"
    assert source_view(base | {"effective_from": "2025-09-30"}, today).not_in_force_until is None
    assert source_view(base, today).not_in_force_until is None  # a v1 turn has no date
    islamic = source_view(base | {"applies_to": "Islamic credit cards (credit card-i)"}, today)
    assert islamic.applies_to == "Islamic credit cards (credit card-i)"


def test_the_real_manifest_lists_six_documents_the_app_can_serve():
    documents = policy_documents()
    assert len({d.code for d in documents}) == len(documents) == 6
    for d in documents:
        re.compile(d.name_pattern)
        assert (settings.raw_pdf_dir / d.file).exists() and d.short_title and d.summary


def test_only_the_complaints_document_backs_any_complaint_step():
    assert COMPLAINT_DOCUMENTS == {"complaints"}
