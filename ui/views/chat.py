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

api = backend()
state = st.session_state
state.setdefault("conversation_id", None)
state.setdefault("turns", [])
state.setdefault("topic", next(iter(TOPICS)))

PAGE_CSS = """
.stMainBlockContainer { padding-top: 2.5rem; max-width: 880px; }
.st-key-ask_header { border-bottom: 1px solid var(--st-border-color, rgba(128,128,128,.25)); padding-bottom: .75rem; }
.st-key-ask_header h1 { font-size: 1.45rem; line-height: 1.3; padding: 0; margin: 0; }
.st-key-ask_header [data-testid="stMarkdownContainer"], .st-key-ask_header [data-testid="stCaptionContainer"] {
  margin-bottom: 0 !important; }
.st-key-header_icon span[role="img"] {
  font-size: 1.35rem; padding: .45rem; border-radius: .6rem; background: rgba(47,109,181,.15); color: #4a8bd6; }
[data-testid="stBottomBlockContainer"] { max-width: 880px; }
[data-testid="stChatInput"] > div { padding: .3rem .5rem .3rem 1rem; }
[data-testid="stChatInput"] textarea { min-height: 2rem !important; }
.st-key-topics button { padding: .7rem .3rem .6rem; height: 100%; }
.st-key-topics button span[data-has-shortcut] { flex-direction: column; gap: .4rem; }
.st-key-topics button p { font-size: .85rem; font-weight: 500; white-space: nowrap; }
.st-key-questions button > div, .st-key-questions button span[data-has-shortcut] { width: 100%; }
.st-key-questions button span[data-has-shortcut] { flex-direction: row-reverse; justify-content: space-between; }
.st-key-questions button p { font-size: .9rem; text-align: left; }
@media (max-width: 640px) {
  .stMainBlockContainer { padding-top: 4rem; }
  .st-key-topics [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .5rem; }
  .st-key-topics [data-testid="stColumn"] { flex: 1 1 calc(33.3% - .5rem) !important; min-width: calc(33.3% - .5rem) !important; }
}
"""


def topic_css(selected: str, dark: bool) -> str:
    """Each tile's icon square in its topic's tint; the selected tile filled with it."""
    rules = []
    for index, (name, topic) in enumerate(TOPICS.items()):
        fill, ink = (
            (topic.tint.dark_fill, topic.tint.dark_ink) if dark else (topic.tint.light_fill, topic.tint.light_ink)
        )
        key = f".st-key-topic_{index}"
        rules.append(
            f"{key} [data-testid='stIconMaterial'] {{ background: {fill}; color: {ink}; font-size: 1.4rem; "
            "padding: .5rem; border-radius: .65rem; }"
        )
        if name == selected:
            rules.append(
                f"{key} button {{ background: {fill}; border: 1.5px solid {ink}; }} {key} button p {{ color: {ink}; }}"
            )
            rules.append(f".st-key-questions [data-testid='stIconMaterial'] {{ color: {ink}; }}")
    return "\n".join(rules)


def pick(name: str) -> None:
    state.topic = name


def ask(question: str) -> None:
    """A clicked example is asked once: it's kept until the page asks it, then removed."""
    state.example_question = question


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
    left = questions_left()
    if left is not None:
        st.caption(f"{left} questions left in this session")

st.html(f"<style>{PAGE_CSS}{topic_css(state.topic, st.context.theme.type == 'dark')}</style>")

with st.container(key="ask_header", horizontal=True, vertical_alignment="center", gap="small"):
    st.container(key="header_icon", width="content").markdown(":material/account_balance:")
    with st.container(gap=None):
        st.title("Your bank and your rights")
        st.caption("Answers from Bank Negara Malaysia's policy documents · not legal or financial advice")

for turn in state.turns:
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant"):
        render_turn(turn, api)

question = st.chat_input(
    "Describe what happened with your bank…",
    max_chars=settings.max_question_chars,
    submit_mode="disable",
)

if not state.turns:
    intro = st.empty()
    with intro.container():
        st.caption("What happened?")
        with st.container(key="topics"):
            tiles = zip(st.columns(len(TOPICS), gap="small"), TOPICS.items(), strict=True)
            for index, (column, (name, topic)) in enumerate(tiles):
                column.button(
                    topic.label, key=f"topic_{index}", icon=topic.icon, width="stretch", on_click=pick, args=(name,)
                )
        with st.container(key="questions", gap="small"):
            for index, example in enumerate(TOPICS[state.topic].questions):
                st.button(
                    example,
                    key=f"example_{index}",
                    icon=":material/arrow_forward:",
                    width="stretch",
                    on_click=ask,
                    args=(example,),
                )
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
