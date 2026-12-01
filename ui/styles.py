"""The look shared by every page: one centred column, a quiet type scale, answer
cards, citation chips and chat bubbles.

Streamlit's defaults suit data apps (a large title, full width, an avatar on
every message), so each page calls `apply()` once and styles its parts by
container key (`st.container(key="topbar")` becomes `.st-key-topbar`), never
by Streamlit's generated class names, which change between versions.
"""

from __future__ import annotations

import streamlit as st

# Mid-tone accents that read on both the light and the dark theme.
BLUE, GREEN, AMBER = "#378ADD", "#1D9E75", "#BA7517"

BASE_CSS = f"""
.stMainBlockContainer {{ max-width: 860px; padding-top: 4.25rem; padding-bottom: 2.5rem; }}
[data-testid="stBottomBlockContainer"] {{ max-width: 860px; }}
[data-testid="stChatInput"] > div {{ padding: .3rem .5rem .3rem 1rem; }}
[data-testid="stChatInput"] textarea {{ min-height: 2rem !important; }}
h1 {{ font-size: 1.5rem !important; }}

/* Sticky on Streamlit's wrapper: a sticky element only sticks inside its parent, and the wrapper is as tall as the bar. */
[data-testid="stLayoutWrapper"]:has(> .st-key-topbar), .st-key-topbar:not([data-testid="stLayoutWrapper"] > *) {{
  position: sticky; top: 3.75rem; z-index: 99; background: var(--page-background); }}
.st-key-topbar {{ padding: .45rem 0 .55rem; margin-bottom: .5rem; border-bottom: 1px solid rgba(128,128,128,.22);
  background: var(--page-background); flex-wrap: nowrap !important; }}
.st-key-topbar [data-testid="stElementContainer"]:first-child {{ min-width: 0; flex: 1 1 auto; }}
.st-key-topbar [data-testid="stCaptionContainer"] p {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
header[data-testid="stHeader"] {{ background: var(--page-background); }}
.st-key-topbar p {{ margin: 0; }}

[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
  flex-direction: row-reverse; background: transparent; padding: 0; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageAvatarUser"] {{
  display: none; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  flex: 0 1 auto; max-width: 80%; margin-left: auto; padding: .55rem .85rem;
  border-radius: 1rem 1rem .25rem 1rem; background: rgba(128,128,128,.14); }}
[data-testid="stChatMessage"] {{ background: transparent; }}

div[class*="st-key-card_"] {{ border: 1px solid rgba(128,128,128,.22); border-left-width: 3px;
  border-radius: 0 .5rem .5rem 0; padding: .55rem .9rem .2rem; }}
div[class*="st-key-card_must"] {{ border-left-color: {BLUE}; }}
div[class*="st-key-card_action"] {{ border-left-color: {GREEN}; }}
div[class*="st-key-card_should_or_may"] {{ border-left-color: {AMBER}; }}
div[class*="st-key-card_"] ul, div[class*="st-key-card_"] ol {{ margin-bottom: .35rem; }}
div[class*="st-key-card_"] a, div[class*="st-key-goodtoknow_"] a {{
  display: inline-block; font-size: .72rem; line-height: 1.5; padding: 0 .45rem; margin-left: .15rem;
  border: 1px solid rgba(128,128,128,.4); border-radius: 999px; text-decoration: none; white-space: nowrap; }}

div[class*="st-key-suggestions_"] button {{ border-radius: 999px; padding: .2rem .8rem; min-height: 0; }}
div[class*="st-key-suggestions_"] button {{ height: auto; max-width: 100%; }}
div[class*="st-key-suggestions_"] button * {{ white-space: normal !important; text-overflow: clip !important; }}
div[class*="st-key-suggestions_"] button p {{ font-size: .85rem; text-align: left; }}

[data-testid="stSidebarUserContent"] {{ padding-top: 1rem; padding-bottom: 1rem; }}
/* The sidebar's stack fills the window, and the block of page links and status sits at its end. */
[data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > .st-key-sidebar_bottom) {{
  min-height: calc(100vh - 6.5rem); }}
[data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_bottom) {{ margin-top: auto; }}
.st-key-sidebar_status {{ border-top: 1px solid rgba(128,128,128,.22); padding-top: .5rem; margin-top: .35rem; }}
[data-testid="stSidebarUserContent"] [data-testid="stPageLink"] a {{ padding: .3rem .55rem; }}
.st-key-sidebar_brand [data-testid="stPageLink"] a {{ background: transparent; font-size: 1rem; padding-left: 0; }}
.st-key-recents button {{ justify-content: flex-start; text-align: left; min-height: 0; padding: .3rem .55rem; }}
.st-key-recents button p {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: .875rem; }}
.st-key-recents button > div, .st-key-recents button span[data-has-shortcut] {{ width: 100%; min-width: 0; }}
@media (max-width: 640px) {{ .stMainBlockContainer {{ padding-top: 3.5rem; padding-bottom: 2rem; }} }}
"""


def apply(extra: str = "") -> None:
    """The sticky top bar must hide what scrolls under it, so it takes the theme's page colour."""
    background = st.get_option(f"theme.{'dark' if dark() else 'light'}.backgroundColor")
    st.html(f"<style>:root {{ --page-background: {background}; }}{BASE_CSS}{extra}</style>")


def dark() -> bool:
    return st.context.theme.type == "dark"
