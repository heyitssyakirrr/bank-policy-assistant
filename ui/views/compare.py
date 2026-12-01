"""Compare: the same question in both modes, side by side.

Each side starts a fresh conversation, so neither has history the other
lacks. Both share the search engine, the generator and the verifier, so
the difference is only in who decides the steps.
"""

import streamlit as st

from ui import styles
from ui.backend import backend
from ui.components import can_ask, render_turn, result_badge, stream_turn

EXAMPLES = [
    "Someone used my credit card online and the bank wants me to pay first while it investigates. Is that allowed?",
    "My BNPL payment was one day late and they charged me a fee. Can they?",
    "What does para 9.1 say?",
    "What is Maybank's credit card interest rate?",
]
SIDES = {
    "traditional": ("Traditional RAG", "One search with the question as typed, then the answer."),
    "agentic": ("Agentic RAG", "Plans the searches, checks the evidence, follows cross-references."),
}

api = backend()
results: dict = st.session_state.setdefault("compare_results", {})


def use_example() -> None:
    st.session_state.compare_question = st.session_state.compare_example
    st.session_state.compare_example = None


styles.apply()
st.title("Compare modes")
st.caption(
    "The same question, answered both ways. Both modes share the search engine, the generator (which writes "
    "the answer) and the verifier (which checks the citations). The difference is whether code or the model "
    "decides the steps, and the extra passages the model's decisions fetch."
)
st.pills("Examples", EXAMPLES, key="compare_example", on_change=use_example)
with st.form("compare", border=False):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        question = st.text_input("Question", key="compare_question", placeholder="Ask a question to compare")
        submitted = st.form_submit_button("Compare", type="primary", icon=":material/compare_arrows:")

columns = dict(zip(SIDES, st.columns(2, gap="medium"), strict=True))
panels = {}
for mode, column in columns.items():
    title, description = SIDES[mode]
    panels[mode] = column.container(border=True)
    panels[mode].subheader(title)
    panels[mode].caption(description)

if submitted and question.strip() and can_ask(count=2):
    results.clear()
    results["question"] = question
    for mode, panel in panels.items():
        with panel:
            asked = stream_turn(api, question, mode, conversation_id=None, remember=False)
        results[mode], results[f"{mode}_error"] = asked.turn, asked.error
    st.rerun()

if results.get("question"):
    for mode, panel in panels.items():
        with panel:
            if results.get(mode):
                render_turn(results[mode], api)
            else:  # kept across the rerun, so a limit or an outage is explained, not just "no answer"
                st.error(results.get(f"{mode}_error") or "No answer.", icon=":material/error:")
    if results.get("traditional") and results.get("agentic"):
        st.subheader("What each mode did")
        rows = {  # every cell is text: a column mixing numbers and words can't be shown as one type
            SIDES[mode][0]: {
                "Result": result_badge(turn)[0],
                "Statements": str(len(turn["statements"])),
                "Sources cited": str(len(turn["sources"])),
                "Agent steps": str(len(turn["steps"])),
                "LLM calls": str(turn["llm_calls"]),
                "Tokens": f"{turn['input_tokens'] + turn['output_tokens']:,}",
                "Time": f"{turn['latency_ms'] / 1000:.1f} s",
            }
            for mode in SIDES
            if (turn := results[mode])
        }
        st.table(rows)
