"""The corpus: the policy documents the assistant answers from.

Read once from the reviewed ingestion manifest (app/data/ingest_manifest.yaml),
so the agent, the API and the UI name the documents exactly as ingestion
indexed them, and adding a document never means editing code. Only the
fields the running app needs are read; ingestion has its own loader.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import yaml
from pydantic import BaseModel

MANIFEST_PATH = Path(__file__).resolve().parents[1] / "data" / "ingest_manifest.yaml"


class PolicyDocument(BaseModel):
    code: str  # "card": what the index, the planner and gold labels use
    title: str  # "Credit Card and Credit Card-i Policy Document"
    short_title: str  # "Credit Card PD": citation chips and progress steps
    file: str  # the PDF in app/data/raw_pdfs, opened at the cited page
    name_pattern: str  # how users name it, e.g. "\\bcredit[- ]cards?\\b"
    summary: str  # what customers can ask it about: the planner's catalogue
    about_complaints: bool = False  # any passage of it can back a "you can complain" step (verifier check 10)

    def is_named_in(self, text: str) -> bool:
        return re.search(self.name_pattern, text, re.IGNORECASE) is not None


@cache
def policy_documents(path: Path = MANIFEST_PATH) -> tuple[PolicyDocument, ...]:
    entries = yaml.safe_load(path.read_text(encoding="utf-8"))["documents"]
    return tuple(
        PolicyDocument.model_validate({k: e[k] for k in PolicyDocument.model_fields if k in e}) for e in entries
    )


def document(code: str) -> PolicyDocument | None:
    return next((d for d in policy_documents() if d.code == code), None)


DOCUMENT_CODES: tuple[str, ...] = tuple(d.code for d in policy_documents())
COMPLAINT_DOCUMENTS: frozenset[str] = frozenset(d.code for d in policy_documents() if d.about_complaints)


def short_title(code: str) -> str:
    found = document(code)
    return found.short_title if found else code
