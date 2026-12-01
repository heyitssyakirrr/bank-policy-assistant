"""Pieces shared by the pages: the answer-mode setting, the visitor's limits and
history, the live step timeline, and how an answered turn looks.

A turn (a TurnView dict) is drawn in two layers (PROJECT_PLAN §14.4): what a
customer reads (a verdict chip and the short answer, then cards for "Your bank
must", "What you can do now" and "Your bank should or may", each statement with
citation chips and any date or product badge; "Good to know" folded), and the
proof in one dropdown (the policy wording, the agent's steps, the cost). The
last answer of a conversation offers its suggested follow-up questions.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, NamedTuple

import streamlit as st

from app.core.config import settings
from ui.backend import Backend

MODES = {"Agentic": "agentic", "Traditional": "traditional"}
STATUS_BADGES = {  # (label, colour, icon)
    "answered": ("Answered", "green", ":material/check_circle:"),
    "partially_answered": ("Partly answered", "orange", ":material/rule:"),
    "not_covered": ("Not in the documents", "gray", ":material/block:"),
    "cancelled": ("Stopped", "gray", ":material/stop_circle:"),
    "error": ("Error", "red", ":material/error:"),
}
OUTCOME_BADGES = {
    "clarify": ("Needs clarification", "blue", ":material/help:"),
    "out_of_scope": ("Outside the documents", "gray", ":material/block:"),
    "small_talk": ("Hello", "gray", ":material/waving_hand:"),
    "unavailable": ("Couldn't answer right now", "red", ":material/cloud_off:"),
}
# Group order and titles: the bank's duties, then the customer's own steps, then the rest.
OBLIGATION_GROUPS = {
    "must": ("Your bank must", "blue", ":material/gavel:"),
    "action": ("What you can do now", "green", ":material/checklist:"),
    "should_or_may": ("Your bank should or may", "orange", ":material/tune:"),
    "information": ("Good to know", "gray", ":material/info:"),
}
# The generator opens its summary with a verdict ("Yes, ...", "Possibly: it depends on ..."): shown as a chip.
# Only when punctuation follows it: "No later than 14 days" and "No-one can" are not verdicts.
VERDICT_RE = re.compile(r"(yes|no|possibly|not yet|it depends)\s*[,:;.!—–]\s*", re.IGNORECASE)
VERDICT_COLOURS = {"Yes": "green", "No": "red", "Possibly": "orange", "It depends": "orange", "Not yet": "blue"}
ASSISTANT_AVATAR = ":material/account_balance:"
PROVISION_LABELS = {"S": "Standard (S): the bank must comply", "G": "Guidance (G): encouraged, not required"}
MODE_HELP = (
    "Agentic: the model plans the searches, runs them in parallel, checks the evidence and searches again "
    "if something is missing. Traditional: one search, then the answer."
)


# ---------------------------------------------------------------- settings


MODE_STORE, MODE_KEY = "mode_label", "_mode_label"


def mode_setting() -> str:
    """The Ask page's top-bar toggle. Its choice is kept under MODE_STORE too, because
    Streamlit drops a widget's state while its page isn't shown."""
    state = st.session_state
    state.setdefault(MODE_STORE, next(iter(MODES)))

    def keep() -> None:
        if state[MODE_KEY] is not None:  # a segmented control can be clicked off
            state[MODE_STORE] = state[MODE_KEY]

    st.segmented_control(
        "Answer mode",
        list(MODES),
        key=MODE_KEY,
        default=state[MODE_STORE],
        required=True,
        on_change=keep,
        help=MODE_HELP,
        label_visibility="collapsed",
    )
    return MODES[state[MODE_STORE]]


def use_mode(mode: str) -> None:
    """Switch the toggle to a reopened chat's mode, so its next question continues the same thread."""
    label = next(label for label, value in MODES.items() if value == mode)
    st.session_state[MODE_STORE] = st.session_state[MODE_KEY] = label


@st.cache_data(ttl=30, show_spinner=False)
def _health(_backend: Backend) -> dict[str, Any]:
    """Counted every 30 s at most, not on every click (it queries Qdrant and Postgres)."""
    return _backend.health()


def health_line(backend: Backend, extra: str = "") -> None:
    """The sidebar's status line: "Ready · 18 questions left", the index size on hover."""
    status = _health(backend)
    if status.get("status") == "ok":
        points = status.get("qdrant", {}).get("points")
        st.caption(
            ":green[:material/check_circle:] Ready" + extra,
            help=f"{points:,} passages indexed" if points else None,
        )
    else:
        st.caption(":material/warning: Some services are unavailable: answers may fail.")


# ---------------------------------------------------------------- the visitor's limits and history


def questions_left() -> int | None:
    """None = no per-visitor limit."""
    if not settings.questions_per_session:
        return None
    return max(settings.questions_per_session - st.session_state.get("questions_asked", 0), 0)


def can_ask(count: int = 1) -> bool:
    """Shows why not when the visitor's limit is used up."""
    left = questions_left()
    if left is not None and left < count:
        st.info(
            "You have used this demo's questions for this session. Thank you for trying it! "
            "Answers you received are still in your history.",
            icon=":material/hourglass_empty:",
        )
        return False
    return True


def _count_question() -> None:
    """Called when a question has really started, so refusals and outages don't use up the allowance."""
    st.session_state["questions_asked"] = st.session_state.get("questions_asked", 0) + 1


HISTORY_SHOWN = 50  # the API's list limit too


def remember_conversation(conversation_id: str | None) -> None:
    """The visitor's own conversations (this browser session), newest first."""
    if conversation_id:
        mine: list[str] = st.session_state.setdefault("my_conversations", [])
        if conversation_id in mine:
            mine.remove(conversation_id)
        mine.insert(0, conversation_id)


def my_conversations(backend: Backend) -> list[dict[str, Any]]:
    return backend.conversations(st.session_state.get("my_conversations", [])[:HISTORY_SHOWN])


# ---------------------------------------------------------------- a turn, live


class Asked(NamedTuple):
    turn: dict[str, Any] | None  # None: it failed, and `error` says why
    conversation_id: str | None  # kept even when the turn failed, so the next question stays in it
    error: str | None = None


INTERRUPTED_MESSAGE = "The answer was interrupted. Please ask again."


def stream_turn(
    backend: Backend, question: str, mode: str, conversation_id: str | None, remember: bool = True
) -> Asked:
    """Ask, showing each agent step as it finishes (and an error, if any)."""
    started: dict[str, Any] = {}
    previous_ms = 0
    label = "Reading the question"
    with st.status(f":shimmer[{label}]", type="compact", expanded=True) as status:
        for event in backend.chat(question, mode, conversation_id):
            match event["type"]:
                case "start":
                    started = event
                    _count_question()
                    if remember:  # Compare's runs stay out of Recents
                        remember_conversation(event["conversation_id"])
                    if event["pii_masked"]:
                        st.caption(f":material/shield: Masked before processing: {', '.join(event['pii_masked'])}")
                case "step":
                    _step(event, event["ms"] - previous_ms)
                    previous_ms = event["ms"]
                    label = live_label(event, label)
                    status.update(label=f":shimmer[{label}]")
                case "answer":
                    turn = event["turn"]
                    status.update(label=_steps_label(turn), state="complete", expanded=False)
                    return Asked(turn, turn["conversation_id"])
                case "error":
                    status.update(label="Could not finish", state="error", expanded=False)
                    st.error(event["message"], icon=":material/error:")
                    return Asked(None, started.get("conversation_id", conversation_id), event["message"])
        status.update(label="Could not finish", state="error", expanded=False)
    st.error(INTERRUPTED_MESSAGE, icon=":material/error:")
    return Asked(None, started.get("conversation_id", conversation_id), INTERRUPTED_MESSAGE)


def live_label(step: dict[str, Any], current: str) -> str:
    """The running status line: the step's last line; a step without lines (finish) keeps the current one."""
    return step["lines"][-1] if step["lines"] else current


def obligation_groups(statements: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    """Statements in OBLIGATION_GROUPS order (empty groups left out). An unknown
    obligation from an old stored turn goes under "Good to know" rather than vanishing."""

    def group(statement: dict[str, Any]) -> str:
        return statement["obligation"] if statement["obligation"] in OBLIGATION_GROUPS else "information"

    return [(o, items) for o in OBLIGATION_GROUPS if (items := [s for s in statements if group(s) == o])]


def _step(step: dict[str, Any], took_ms: int) -> None:
    """One entry of the step timeline (consecutive "step" containers are joined),
    with the time since the previous step finished."""
    if not step["lines"]:
        return
    with st.status(f"{step['title']} · {took_ms / 1000:.1f} s", type="step", state="complete"):
        for line in step["lines"]:
            st.markdown(line)


def _steps_label(turn: dict[str, Any]) -> str:
    verified = " · citations verified" if turn["verified"] else ""
    return f"How it was answered · {len(turn['steps'])} steps · {turn['latency_ms'] / 1000:.1f} s{verified}"


# ---------------------------------------------------------------- a turn, answered


LIST_START_RE = re.compile(r"^(\d{1,2})\.", re.M)


def _quote(snippet: str) -> str:
    """A passage as a quote block. "11. In respect of…" would render as list item 11, so the dot is escaped."""
    return "> " + LIST_START_RE.sub(r"\1\\.", snippet).replace("\n", "\n> ")


def result_badge(turn: dict[str, Any]) -> tuple[str, str, str | None]:
    """(label, colour, icon): a refusal or clarifying question first, else the answer's status."""
    return OUTCOME_BADGES.get(turn["outcome"]) or STATUS_BADGES.get(turn["status"], ("Unknown", "gray", None))


def verdict(turn: dict[str, Any]) -> tuple[str | None, str]:
    """('Possibly', 'Your bank must…') when the summary opens with a verdict, as the
    generator is asked to; (None, summary) otherwise, or for a refusal."""
    summary = turn["summary"]
    match = VERDICT_RE.match(summary) if turn["statements"] and turn["outcome"] == "answer" else None
    if not match or not summary[match.end() :]:
        return None, summary
    return _sentence_case(match.group(1).lower()), _sentence_case(summary[match.end() :])


def _sentence_case(text: str) -> str:
    return text[:1].upper() + text[1:]  # str.capitalize() would lowercase "Islamic"


def statement_badges(statement: dict[str, Any], sources: dict[str, dict[str, Any]]) -> list[str]:
    """Date and product badges from the statement's sources: ":orange-badge[From 1 January 2027]"."""
    cited = [sources[i] for i in statement["sources"] if i in sources]
    badges = [f":orange-badge[From {s['not_in_force_until']}]" for s in cited if s.get("not_in_force_until")]
    badges += [f":violet-badge[{_sentence_case(s['applies_to'])} only]" for s in cited if s.get("applies_to")]
    return list(dict.fromkeys(badges))


def _chips(statement: dict[str, Any], sources: dict[str, dict[str, Any]], backend: Backend, one_document: bool) -> str:
    """Citation chips: "9.6" (or "e-Banking Fraud PD 9.6" when the answer cites two documents),
    the full reference on hover, the PDF at that page on click."""
    chips = []
    for source in (sources[i] for i in statement["sources"] if i in sources):
        text = source.get("paragraph") if one_document and source.get("paragraph") else source["label"]
        chips.append(f'[{text}]({backend.pdf_link(source["pdf_url"])} "{source["citation"]}")')
    return " ".join(chips)


def _statement_line(statement: dict[str, Any], sources: dict[str, Any], backend: Backend, one_document: bool) -> str:
    badges = " ".join(statement_badges(statement, sources))
    return f"{statement['text']} {badges} {_chips(statement, sources, backend, one_document)}"


def render_turn(turn: dict[str, Any], backend: Backend, on_suggestion: Callable[[str], None] | None = None) -> None:
    """One answer: the verdict and short answer, the cards, then the proof folded away.
    `on_suggestion` shows the suggested questions (on the conversation's last answer only)."""
    turn_id = turn["turn_id"]
    sources = {s["id"]: s for s in turn["sources"]}
    one_document = len({s.get("document") for s in sources.values()}) <= 1
    chip, summary = verdict(turn)
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        if chip:
            st.badge(chip, color=VERDICT_COLOURS[chip])
        if not chip or turn["status"] != "answered":  # "Partly answered" stays visible next to a verdict
            label, color, icon = result_badge(turn)
            st.badge(label, color=color, icon=icon)
        if turn["verified"] and turn["statements"]:
            st.caption(":material/verified_user: Citations verified")
    st.markdown(summary)

    groups = dict(obligation_groups(turn["statements"]))
    for obligation, (title, color, icon) in OBLIGATION_GROUPS.items():
        if obligation == "information" or obligation not in groups:
            continue
        lines = [_statement_line(s, sources, backend, one_document) for s in groups[obligation]]
        bullets = (
            [f"{n}. {line}" for n, line in enumerate(lines, 1)]
            if obligation == "action"
            else [f"- {line}" for line in lines]
        )
        with st.container(key=f"card_{obligation}_{turn_id}"):
            st.markdown(f"**:{color}[{icon} {title}]**\n\n" + "\n".join(bullets))
    if "information" in groups:
        with st.expander(f"Good to know · {len(groups['information'])}", icon=":material/info:"):
            with st.container(key=f"goodtoknow_{turn_id}"):
                lines = [_statement_line(s, sources, backend, one_document) for s in groups["information"]]
                st.markdown("\n".join(f"- {line}" for line in lines))
    if turn.get("gaps"):
        st.caption(f":material/info: {turn['gaps']}")
    for note in turn["notes"]:
        st.caption(f":material/info: {note}")

    with st.expander(_proof_label(turn, len(sources)), icon=":material/menu_book:"):
        for source in sources.values():
            _source(source, backend)
        if turn["steps"]:
            st.markdown("**How it was answered**")
            st.markdown("\n".join(_step_line(step, previous) for step, previous in _with_previous_ms(turn["steps"])))
        st.caption(" · ".join(_cost_facts(turn)))

    if on_suggestion and turn.get("suggested_questions"):
        with st.container(key=f"suggestions_{turn_id}", horizontal=True, gap="small"):
            for index, question in enumerate(turn["suggested_questions"]):
                st.button(
                    question,
                    key=f"suggestion_{turn_id}_{index}",
                    icon=":material/subdirectory_arrow_right:",
                    on_click=on_suggestion,
                    args=(question,),
                )
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.caption(turn["disclaimer"])
        _feedback(turn, backend)


def _proof_label(turn: dict[str, Any], passages: int) -> str:
    parts = [f"{passages} passage{'s' if passages != 1 else ''}"] if passages else []
    return " · ".join(["Sources and how it was answered", *parts, f"{turn['latency_ms'] / 1000:.1f} s"])


def _source(source: dict[str, Any], backend: Backend) -> None:
    provision = (
        f"{source['example']} box: an example, not an obligation"
        if source.get("example")
        else PROVISION_LABELS.get(source["provision"] or "", "Appendix, table or text: no S/G marker")
    )
    extra = [f"applies to {source['applies_to']} only"] if source.get("applies_to") else []
    if source.get("not_in_force_until"):
        extra.append(f"takes effect on {source['not_in_force_until']}")
    st.markdown(f"**{source['citation']}**  \n:gray[{'; '.join([provision, *extra])}]")
    st.markdown(_quote(source["snippet"]))
    st.markdown(f"[Open in the PDF]({backend.pdf_link(source['pdf_url'])})")


def _with_previous_ms(steps: list[dict[str, Any]]) -> list[tuple[dict[str, Any], int]]:
    return list(zip(steps, [0] + [s["ms"] for s in steps[:-1]], strict=True))


def _step_line(step: dict[str, Any], previous_ms: int) -> str:
    """A finished turn's step as one list item (expanders can't nest the live timeline's status boxes)."""
    took = (step["ms"] - previous_ms) / 1000
    return f"- **{step['title']}** · {took:.1f} s: " + "; ".join(step["lines"])


def _cost_facts(turn: dict[str, Any]) -> list[str]:
    models = list(dict.fromkeys(m.split(":", 1)[-1] for m in turn["models"]))  # a fallback shows up here
    return [
        f"{turn['mode'].capitalize()} mode",
        *([f"Answered by {' + '.join(models)}"] if models else []),
        f"{turn['llm_calls']} LLM call{'s' if turn['llm_calls'] != 1 else ''}",
        f"{turn['input_tokens'] + turn['output_tokens']:,} tokens",
    ]


def _feedback(turn: dict[str, Any], backend: Backend) -> None:
    """Posts each new rating (feedback rows are append-only: the latest wins)."""
    key = f"feedback-{turn['turn_id']}"
    rating = st.feedback("thumbs", key=key)
    sent: dict[str, int] = st.session_state.setdefault("feedback_sent", {})
    if rating is None or sent.get(key) == rating:
        return
    if backend.feedback(turn["turn_id"], 1 if rating == 1 else -1):
        sent[key] = rating
        st.toast("Thanks for the feedback.", icon=":material/check:")
    else:
        st.toast("Feedback could not be saved. Please try again.", icon=":material/error:")
