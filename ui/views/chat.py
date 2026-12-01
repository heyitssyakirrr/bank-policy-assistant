"""Ask: a customer's questions, answered with citations; follow-ups, and the agent's steps live."""

import streamlit as st

from app.core.config import settings
from ui import styles
from ui.backend import backend
from ui.components import ASSISTANT_AVATAR, can_ask, mode_setting, render_turn, stream_turn
from ui.guide_content import TOPICS

api = backend()
state = st.session_state
state.setdefault("conversation_id", None)
state.setdefault("turns", [])
state.setdefault("topic", next(iter(TOPICS)))

PAGE_CSS = """
.st-key-hero { margin: .75rem 0 .9rem; }
.st-key-hero, .st-key-hero [data-testid="stMarkdownContainer"], .st-key-hero h1,
.st-key-hero [data-testid="stCaptionContainer"] { text-align: center; width: 100%; }
.st-key-hero [data-testid="stMarkdownContainer"], .st-key-hero [data-testid="stCaptionContainer"] { margin-bottom: 0 !important; }
.st-key-hero h1 { font-size: 1.35rem !important; padding: .5rem 0 .1rem; margin: 0; }
.st-key-hero span[role="img"] {
  font-size: 1.6rem; padding: .5rem; border-radius: .75rem; background: rgba(55,138,221,.16); color: #378ADD; }
.st-key-topics button { padding: .7rem .3rem .6rem; height: 100%; }
.st-key-topics button span[data-has-shortcut] { flex-direction: column; gap: .4rem; }
.st-key-topics button p { font-size: .85rem; font-weight: 500; white-space: nowrap; }
.st-key-questions button > div, .st-key-questions button span[data-has-shortcut] { width: 100%; }
.st-key-questions button span[data-has-shortcut] { flex-direction: row-reverse; justify-content: space-between; }
.st-key-questions button p { font-size: .9rem; text-align: left; }
@media (max-width: 640px) {
  .st-key-hero { margin: 0 0 .5rem; }
  .st-key-hero span[role="img"], .st-key-hero [data-testid="stCaptionContainer"] { display: none !important; }
  .st-key-hero h1 { font-size: 1.2rem !important; padding-top: 0; }
  .st-key-topics button { padding: .5rem .2rem .45rem; }
  .st-key-questions button { padding-top: .35rem; padding-bottom: .35rem; }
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
    """A clicked example or follow-up is asked once: it's kept until the page asks it, then removed."""
    state.example_question = question


styles.apply(PAGE_CSS + topic_css(state.topic, styles.dark()))

titles = {c["id"]: c["title"] for c in state.get("conversations", [])}
with st.container(key="topbar", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.caption(titles.get(state.conversation_id, "Your bank and your rights"))
    mode = mode_setting()

if not state.turns:
    intro = st.empty()
    with intro.container():
        with st.container(key="hero", gap=None, horizontal_alignment="center"):
            st.markdown(":material/account_balance:")
            st.title("What happened with your bank?")
            st.caption("Answers from Bank Negara Malaysia's policy documents · not legal or financial advice")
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

for index, turn in enumerate(state.turns):
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
        render_turn(turn, api, on_suggestion=ask if index == len(state.turns) - 1 else None)

question = st.chat_input(
    "Ask a follow-up…" if state.turns else "Describe what happened with your bank…",
    max_chars=settings.max_question_chars,
    submit_mode="disable",
)
question = question or state.pop("example_question", None)
if question and not state.turns:
    intro.empty()

if question and can_ask():
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
        asked = stream_turn(api, question, mode, state.conversation_id)
    state.conversation_id = asked.conversation_id
    if asked.turn is not None:
        state.turns.append(asked.turn)
        st.rerun()  # redraw from history: the conversation appears in the sidebar
