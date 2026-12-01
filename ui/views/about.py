"""How it works: the system in one page, for a first-time visitor."""

import streamlit as st

from ui import styles

styles.apply()
st.title("How it works")
st.caption(
    "An agentic RAG assistant for bank customers, over six Bank Negara Malaysia policy documents. It answers "
    "only from them, cites every statement to its paragraph and page, dates rules that aren't in force yet, "
    "and says when the documents don't cover a question."
)

st.subheader("The problem it solves")
st.markdown(
    "Something happens with your bank: money leaves your account after a scam SMS, your instalment goes up, a "
    "card you never asked for arrives, your complaint is ignored. BNM's rules say what the bank must do, but "
    "they sit in long documents written for banks. The assistant reads your situation and answers in plain "
    "words: what your bank must do, what it may do, and what you can do next."
)

st.subheader("Two modes, one engine")
left, right = st.columns(2, gap="medium")
with left.container(border=True):
    st.markdown("**Traditional RAG**: code decides every step")
    st.markdown("Search → Write → Verify")
    st.caption("One search with the question as typed. Fast and cheap, but it can't notice what it missed.")
with right.container(border=True):
    st.markdown("**Agentic RAG**: the model decides, code sets the limits")
    st.markdown(
        "Plan → Search or look up, in parallel → Review → *search again if needed, at most 2 rounds* → Write → Verify"
    )
    st.caption(
        'The planner turns a customer\'s words into the documents\' words ("scam" → "unauthorised '
        'transaction"), splits a question with two parts, and refuses advice or live rates before searching. '
        "The reviewer follows cross-references such as Personal Financing 11.8 → 11.4."
    )
st.markdown(
    "Both modes share the same search engine, the generator (which writes the answer) and the verifier "
    "(which checks the citations), so the difference between them comes from the agent's decisions, "
    "including the extra passages those decisions fetch. Try it on the **Compare modes** page."
)

st.subheader("The search engine")
st.markdown(
    "- **676 passages**, one per numbered paragraph or table, each labelled with its document, section, "
    "S/G marker, page, the date it takes effect, and the product it's for (conventional or Islamic card).\n"
    "- **Hybrid search**: meaning (Gemini embeddings) and exact words (BM25, which keeps paragraph numbers "
    "like 13.3 whole), merged with reciprocal rank fusion.\n"
    "- **Exact lookup** when a paragraph is named, then a **reranker** (Cohere) re-scores the top 30."
)

st.subheader("Why you can trust the citations")
st.markdown(
    "- The model never types a citation: it refers to passages by label (E1, E2…) and code turns each "
    "label into the paragraph and page.\n"
    "- Code checks every statement: the label exists, the quote really is in that passage, a MUST is not "
    'backed only by guidance (G), a rule not yet in force says from when, a "you can complain" step '
    "cites a passage about complaints, and a passage the answer depends on is not left out. One failed check means one rewrite with the problems listed; whatever still fails "
    "is removed.\n"
    "- MyKad (NRIC) numbers are masked before anything reaches the model, the logs or the database, and "
    "every answer is stored in an append-only audit log."
)

st.subheader("Known limits")
st.markdown(
    "- It explains BNM's rules, not your bank's own terms, rates or fees, and it can't say whether your bank "
    "broke a rule: only that the rule exists and how to complain.\n"
    "- Not covered yet: debt collection practices and the fees-and-charges guidelines (BNM documents the "
    "credit card rules refer to), investments, hire purchase.\n"
    "- Traditional mode has no planner, so for a question the documents don't cover it often says what the "
    "rules don't cover and lists related rules instead of declining; Agentic mode declines.\n"
    "- English only for now. An agentic answer takes about 8 s (up to about 20 s), a traditional one about 3 s.\n"
    "- This is a demo on free tiers, so the number of questions per day is limited."
)
st.caption("Based on BNM policy documents. Not legal or financial advice.")
