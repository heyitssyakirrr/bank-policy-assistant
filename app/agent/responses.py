"""Answers that need no search: refusals, greetings and clarifying questions.

Pure code: the planner already decided the route, so writing these costs no
further LLM call. Refusing before any search is the agentic mode's first
safety net for out-of-scope questions (the reviewer is the second).
"""

from __future__ import annotations

from typing import Any

from app.agent.schemas import GroundedAnswer
from app.agent.state import AgentState

OUT_OF_SCOPE = (
    "I can only explain what Bank Negara Malaysia's rules say banks must and may do for you: credit cards, "
    "personal loans and BNPL, floating loan rates, scams and unauthorised transactions, complaints, and fair "
    "treatment. I can't give a bank's current rates or fees, or advice on what you should do with your money; "
    "for those, ask your bank or check its product disclosure sheet."
)
GREETING = (
    "Hello! Tell me what happened with your bank, and I'll explain what the bank must do, what it may do and "
    "what you can do next, quoting Bank Negara Malaysia's rules. For example: \"Money left my account after I "
    'clicked a link in an SMS. Will my bank refund me?"'
)


def respond_directly(state: AgentState) -> dict[str, Any]:
    route = state["plan"].route
    summary = GREETING if route == "small_talk" else OUT_OF_SCOPE
    return {"outcome": route, "answer": GroundedAnswer(status="not_covered", summary=summary)}


def ask_clarification(state: AgentState) -> dict[str, Any]:
    question = state["plan"].clarifying_question
    return {"outcome": "clarify", "answer": GroundedAnswer(status="not_covered", summary=question)}
