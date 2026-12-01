"""The Streamlit app: Ask, Compare modes, Guide, Evaluation and How it works.

    streamlit run ui/app.py      (UI_BACKEND=api needs the API: uvicorn app.main:app)

The pages reach the agent only through ui/backend.py: over HTTP (api) or in
this process (local, for Streamlit Community Cloud). The sidebar is built
here, for every page: a new chat, the visitor's recent chats by their short
titles, then the other pages and the status line.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so `ui` and `app` import when run as a script

import streamlit as st  # noqa: E402

from ui.backend import backend  # noqa: E402
from ui.components import health_line, my_conversations, questions_left, use_mode  # noqa: E402

st.set_page_config(page_title="BNM Policy Assistant", page_icon=":material/account_balance:", layout="wide")
ask = st.Page("views/chat.py", title="Ask", icon=":material/forum:", default=True)
others = [
    st.Page("views/compare.py", title="Compare modes", icon=":material/compare_arrows:"),
    st.Page("views/guide.py", title="Guide", icon=":material/menu_book:"),
    st.Page("views/evaluation.py", title="Evaluation", icon=":material/analytics:"),
    st.Page("views/about.py", title="How it works", icon=":material/account_tree:"),
]
page = st.navigation([ask, *others], position="hidden")
api = backend()
state = st.session_state

with st.sidebar:
    with st.container(key="sidebar_brand"):  # the app name, back to the current chat
        st.page_link(ask, label="**BNM Policy Assistant**", icon=":material/account_balance:")
    if st.button("New chat", icon=":material/edit_square:", width="stretch"):
        state.conversation_id, state.turns = None, []
        st.switch_page(ask)
    conversations = state["conversations"] = my_conversations(api)  # once per run; the Ask page reads it too
    if conversations:
        st.caption("Recents")
        with st.container(key="recents", gap=None):
            for conversation in conversations[:15]:
                current = conversation["id"] == state.get("conversation_id") and page is ask
                if st.button(
                    conversation["title"],
                    key=f"conv-{conversation['id']}",
                    type="secondary" if current else "tertiary",
                    width="stretch",
                ):
                    state.conversation_id = conversation["id"]
                    state.turns = api.conversation(conversation["id"])
                    if state.turns:
                        use_mode(state.turns[-1]["mode"])
                    st.switch_page(ask)
    with st.container(key="sidebar_bottom", gap=None):  # pinned to the bottom of the sidebar (ui/styles.py)
        for other in others:
            st.page_link(other)
        left = questions_left()
        with st.container(key="sidebar_status"):
            health_line(api, f" · {left} questions left" if left is not None else "")

page.run()
