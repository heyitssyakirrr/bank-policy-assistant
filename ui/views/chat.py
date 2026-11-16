"""Ask: questions with cited answers, follow-ups, and the agent's steps live."""

import streamlit as st

from app.core.config import settings
from ui.backend import backend
from ui.components import (
    can_ask,
    health_line,
    mode_setting,
    my_conversations,
    questions_left,
    render_turn,
    stream_turn,
)
from ui.guide_content import TOPICS

# Each is a real situation, and shows something the agent does.
EXAMPLES = {
    "Money left my account after I clicked a link in an SMS. Will my bank refund me?": (
        "Liability and next steps, from the e-banking fraud rules"
    ),
    "My home loan instalment went up after the OPR rose. How fast can the bank do that, and must it tell me?": (
        "Follows the SBR rules from the rate change to the notice"
    ),
    "I earn RM2,500 a month. Can I get a credit card, and is there a limit on how many?": (
        "Reads the income thresholds"
    ),
    "I complained to my bank two weeks ago and heard nothing. What should happen, and where can I go next?": (
        "Turnaround times, then the ombudsman"
    ),
}

api = backend()
state = st.session_state
state.setdefault("conversation_id", None)
state.setdefault("turns", [])


def ask_example() -> None:
    """A clicked example is asked once: the pill is cleared so a rerun can't ask it again."""
    state.example_question, state.example = state.example, None


with st.sidebar:
    mode = mode_setting()
    if st.button("New conversation", icon=":material/add:", width="stretch"):
        state.conversation_id, state.turns = None, []
        st.rerun()
    conversations = my_conversations(api)
    if conversations:
        st.caption("Your conversations")
        for conversation in conversations[:15]:
            current = conversation["id"] == state.conversation_id
            if st.button(
                conversation["title"],
                key=f"conv-{conversation['id']}",
                type="secondary" if current else "tertiary",
                width="stretch",
            ):
                state.conversation_id = conversation["id"]
                state.turns = api.conversation(conversation["id"])
                st.rerun()
    health_line(api)

st.title("Your bank and your rights")
st.caption(
    "Tell me what happened with your bank. I explain what the bank must do, what it may do and what you can "
    "do next, only from Bank Negara Malaysia's policy documents, and every point cites its paragraph. "
    "Not legal or financial advice."
)

for turn in state.turns:
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant"):
        render_turn(turn, api)

question = st.chat_input(
    "Describe what happened: a card, a loan, a scam, a fee, a complaint ...",
    max_chars=settings.max_question_chars,
    submit_mode="disable",
)

if not state.turns:
    intro = st.empty()
    with intro.container():
        st.pills(
            "Try a question",
            list(EXAMPLES),
            key="example",
            on_change=ask_example,
            help=" ".join(f"{q} {what}." for q, what in EXAMPLES.items()),
        )
        st.caption("What you can ask about")
        items = list(TOPICS.items())
        for row in range(0, len(items), 3):
            for column, (name, topic) in zip(st.columns(3), items[row : row + 3], strict=False):
                with column.container(border=True):
                    st.markdown(f"{topic.icon} **{name}**  \n:gray[{topic.short}]")
        st.caption(
            ":material/menu_book: The **Guide** in the sidebar lists everything each topic covers, "
            "with questions to try and the answers to expect."
        )
        left = questions_left()
        if left is not None:
            st.caption(f"{left} questions left in this session.")
    question = question or state.pop("example_question", None)
    if question:
        intro.empty()

if question and can_ask():
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        asked = stream_turn(api, question, mode, state.conversation_id)
    state.conversation_id = asked.conversation_id
    if asked.turn is not None:
        state.turns.append(asked.turn)
        st.rerun()  # redraw from history: the conversation appears in the sidebar
