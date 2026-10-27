"""Loads and validates ingest_manifest.yaml."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

_SECTION_NUMBER_RE = re.compile(r"^(\d{1,2})\s+[A-Za-z(]")  # "8 Shariah concept"
_PARAGRAPH_RE = re.compile(r"^\d{1,2}(?:\.\d{1,2})*$")


class ManifestError(ValueError):
    """Raised for a malformed manifest, with a message that says where."""


def _number(part: str) -> tuple[int, ...]:
    return tuple(int(n) for n in part.split("."))


@dataclass(frozen=True, slots=True)
class ParagraphSet:
    """Paragraphs named the way the documents name them: "18" (section 18 and
    everything under it), "21.2", "10.3-10.13" (a range within one section)."""

    items: tuple[str, ...]

    def __contains__(self, paragraph: str) -> bool:
        if not _PARAGRAPH_RE.match(paragraph):
            return False
        number = _number(paragraph)
        for item in self.items:
            first, _, last = item.partition("-")
            low, high = _number(first), _number(last or first)
            if len(number) >= len(low) and low <= number[: len(low)] <= high:
                return True
        return False


@dataclass(frozen=True, slots=True)
class DocumentSpec:
    code: str
    file: str
    title: str
    short_title: str = ""  # what the UI and citations call it: "Credit Card PD"
    skip_pages: frozenset[int] = frozenset()
    tag_pages: dict[str, frozenset[int]] = field(default_factory=dict)
    effective_from: date | None = None  # the document's effective-date clause
    effective_dates: tuple[tuple[date, ParagraphSet], ...] = ()  # paragraphs with another date
    effective_notes: dict[str, str] = field(default_factory=dict)  # paragraph -> a date detail in words
    applies_to: tuple[tuple[str, ParagraphSet], ...] = ()  # "credit card-i" -> the paragraphs only for it

    def _section(self, paragraph_id: str | None, section_path: Sequence[str]) -> str | None:
        """The paragraph number, or for text under a numbered heading ("8 Shariah
        concept") the section number, so whole-section entries match it too."""
        if paragraph_id:
            return paragraph_id
        numbered = [m.group(1) for h in section_path if (m := _SECTION_NUMBER_RE.match(h))]
        return numbered[-1] if numbered else None

    def effective_for(self, paragraph_id: str | None, section_path: Sequence[str], scope: str) -> date | None:
        where = self._section(paragraph_id, section_path) if scope == "main" else None
        for when, paragraphs in self.effective_dates:
            if where and where in paragraphs:
                return when
        return self.effective_from

    def effective_note_for(self, paragraph_id: str | None, scope: str) -> str | None:
        return self.effective_notes.get(paragraph_id or "") if scope == "main" else None

    def applies_to_for(self, paragraph_id: str | None, section_path: Sequence[str], scope: str) -> str | None:
        where = self._section(paragraph_id, section_path) if scope == "main" else None
        return next((label for label, paragraphs in self.applies_to if where and where in paragraphs), None)

    def tags_for_page(self, page: int) -> tuple[str, ...]:
        return tuple(sorted(tag for tag, pages in self.tag_pages.items() if page in pages))


def parse_page_spec(items: list[int | str], *, where: str) -> frozenset[int]:
    """[1, "3-5"] -> {1, 3, 4, 5}"""
    pages: set[int] = set()
    for item in items or []:
        try:
            if isinstance(item, int):
                pages.add(item)
                continue
            start, _, end = str(item).partition("-")
            first, last = int(start), int(end or start)
        except ValueError as exc:
            raise ManifestError(f"{where}: bad page value {item!r}") from exc
        if first < 1 or last < first:
            raise ManifestError(f"{where}: bad page range {item!r}")
        pages.update(range(first, last + 1))
    return frozenset(pages)


def _date(value: object, *, where: str) -> date | None:
    if value is None or isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ManifestError(f"{where}: bad date {value!r}, expected YYYY-MM-DD") from exc


def _paragraphs(items: object, *, where: str) -> ParagraphSet:
    """["18", "10.3-10.13"] -> ParagraphSet; a typo fails loudly here, not silently at query time."""
    if not isinstance(items, list) or not items:
        raise ManifestError(f"{where}: expected a non-empty list of paragraphs")
    for item in map(str, items):
        first, dash, last = item.partition("-")
        if not _PARAGRAPH_RE.match(first) or (dash and not _PARAGRAPH_RE.match(last)):
            raise ManifestError(f"{where}: bad paragraph {item!r}, expected e.g. '18' or '10.3-10.13'")
    return ParagraphSet(tuple(map(str, items)))


def load_manifest(path: Path) -> list[DocumentSpec]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = raw.get("documents")
    if not isinstance(entries, list) or not entries:
        raise ManifestError(f"{path}: expected a non-empty 'documents' list")

    specs: list[DocumentSpec] = []
    seen_codes: set[str] = set()
    for i, entry in enumerate(entries):
        where = f"{path.name} documents[{i}]"
        missing = [key for key in ("code", "file", "title") if not entry.get(key)]
        if missing:
            raise ManifestError(f"{where}: missing {', '.join(missing)}")
        code = str(entry["code"])
        if code in seen_codes:
            raise ManifestError(f"{where}: duplicate code {code!r}")
        seen_codes.add(code)

        tag_pages = {
            str(tag): parse_page_spec(pages, where=f"{where}.tag_pages.{tag}")
            for tag, pages in (entry.get("tag_pages") or {}).items()
        }
        specs.append(
            DocumentSpec(
                code=code,
                file=str(entry["file"]),
                title=str(entry["title"]),
                short_title=str(entry.get("short_title") or entry["title"]),
                skip_pages=parse_page_spec(entry.get("skip_pages"), where=f"{where}.skip_pages"),
                tag_pages=tag_pages,
                effective_from=_date(entry.get("effective_from"), where=f"{where}.effective_from"),
                effective_dates=tuple(
                    (
                        _date(when, where=f"{where}.effective_dates"),
                        _paragraphs(items, where=f"{where}.effective_dates"),
                    )
                    for when, items in (entry.get("effective_dates") or {}).items()
                ),
                effective_notes={str(k): str(v) for k, v in (entry.get("effective_notes") or {}).items()},
                applies_to=tuple(
                    (str(label), _paragraphs(items, where=f"{where}.applies_to"))
                    for label, items in (entry.get("applies_to") or {}).items()
                ),
            )
        )
    return specs
