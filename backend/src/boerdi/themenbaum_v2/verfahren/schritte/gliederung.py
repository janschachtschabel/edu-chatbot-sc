"""Gliederung eines Strukturdokuments: Markdown → Abschnitte (ohne Sprachmodell), Rückfall auf
die eigenen Überschriften und der Schritt ``map_outline`` (Gliederung → Baum, ein Aufruf).

Nach ``app/pipeline/inputs/outline.py``, ``inputs/outline_tree.py`` und
``steps/map_outline.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0). Seitenmarken:
``<!-- page: N -->``, ``<!-- PageNumber="N" -->``, ``<!-- page_break -->``, ``<!-- PageBreak -->``
und Seitenvorschub.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.text import daten_block

STEP = "map_outline"


class MappedNode(BaseModel):
    title: str
    shorttitle: str
    section_ids: list[str] = Field(default_factory=list)
    children: list[MappedNode] = Field(default_factory=list)


class OutlineMapping(BaseModel):
    order: str
    levels: list[str] = Field(default_factory=list)
    description: str = ""
    nodes: list[MappedNode]


def narrowing(topic: str | None) -> str:
    """With a topic, only the sections that belong to it become nodes (the document may cover
    far more)."""
    if not topic:
        return ""
    return (
        f"\n## Eingrenzung auf das Thema\nDas Thema „{topic}“ grenzt das Dokument ein. "
        f"Übernimm nur Abschnitte, die unmittelbar zu „{topic}“ gehören; Abschnitte, die nur zum "
        "übergeordneten Fach passen, fallen weg. Deckt nur "
        "ein Abschnitt das Thema ab, werden seine Unterabschnitte zu Hauptknoten.\n"
    )


async def map_outline(
    outline: str, lauf: Lauf, topic: str | None = None, *, inputs_block: str = "",
    volltext: str = ""
) -> OutlineMapping:
    """Abweichung vom Generator (Nutzer 15.12., TV-4b): ``volltext`` (der ganze Text der
    Gliederungsdokumente mit Abschnittskennungen) steht hinter der Gliederungsliste. Das
    Antwortbudget richtet sich weiter nur nach der Liste — die Antwort ist der Baum, nicht der
    Text."""
    # B4 (Backend-Review 2): Gliederung und Volltext stammen aus dem Dokument — als Datenabschnitte
    gesamt = daten_block(outline) + (f"\n\n{daten_block(volltext)}" if volltext else "")
    prompt = prompts.render(
        STEP, context=lauf.context, inputs=inputs_block, outline=gesamt, narrowing=narrowing(topic)
    )
    line_count = outline.count("\n") + 1
    budget = max(8000, min(32000, 1500 + line_count * 45))
    return await lauf.complete_json(STEP, prompt, OutlineMapping, max_tokens=budget)


# --- Gliederung lesen ---

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_SETEXT = re.compile(r"^\s{0,3}(=+|-+)\s*$")
_PAGE_SET = re.compile(r"<!--\s*(?:page:\s*(\d+)|PageNumber=\"(\d+)\")\s*-->", re.IGNORECASE)
_PAGE_BREAK = re.compile(r"<!--\s*(?:page_break|PageBreak)\s*-->", re.IGNORECASE)
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
# Quotes, HTML (comments), tables and fences before `---`/`===` are not setext titles but block
# content.
_NOT_A_TITLE = (">", "<", "|", "`", "~")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
# `*` and backticks are always markup; `_` only at word edges, so `snake_case` keeps its underscore.
_EMPHASIS = re.compile(r"[*`]+|(?<!\w)_+|_+(?!\w)")


@dataclass
class Section:
    id: str
    level: int
    title: str
    page: int | None
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines).strip()


def _split_form_feeds(text: str) -> list[str]:
    # A form feed separates pages; turn it into a break marker on its own line.
    return text.replace("\f", "\n<!-- page_break -->\n").splitlines()


class _Parser:
    def __init__(self, has_breaks: bool) -> None:
        self.page: int | None = 1 if has_breaks else None
        self.sections: list[Section] = []
        self.preamble: list[str] = []
        self.fence: str | None = None

    @property
    def body(self) -> list[str]:
        return self.sections[-1].lines if self.sections else self.preamble

    def heading(self, level: int, raw: str) -> bool:
        title = _EMPHASIS.sub("", raw).strip()
        if title:
            self.sections.append(Section(f"s{len(self.sections) + 1}", level, title, self.page))
        return bool(title)

    def page_markers(self, line: str) -> str:
        """Apply the page markers on the line and return what is left of it."""
        for match in _PAGE_SET.finditer(line):
            self.page = int(match.group(1) or match.group(2))
        for _ in _PAGE_BREAK.finditer(line):
            self.page = (self.page or 1) + 1
        return _PAGE_BREAK.sub("", _PAGE_SET.sub("", line))

    def setext(self, line: str) -> bool:
        """`Title` followed by `===` (level 1) or `---` (level 2); a `---` after a blank line
        stays a rule."""
        match = _SETEXT.match(line)
        body = self.body
        previous = body[-1].strip() if body else ""
        if not match or not previous or _LIST_ITEM.match(body[-1]) or previous[0] in _NOT_A_TITLE:
            return False
        title = body.pop()
        if self.heading(1 if match.group(1)[0] == "=" else 2, title):
            return True
        body.append(title)
        return False

    def feed(self, line: str) -> None:
        if fence := _FENCE.match(line):
            marker = fence.group(1)
            if self.fence is None:
                self.fence = marker
            elif marker[0] == self.fence[0] and len(marker) >= len(self.fence):
                self.fence = None
        elif self.fence is None:
            had_marker = _PAGE_SET.search(line) or _PAGE_BREAK.search(line)
            line = self.page_markers(line)
            if had_marker and not line.strip():
                return
            if (match := _HEADING.match(line)) and self.heading(
                len(match.group(1)), match.group(2)
            ):
                return
            if self.setext(line):
                return
        self.body.append(line)


def _without_front_matter(lines: list[str]) -> list[str]:
    """A leading YAML block (`---` … `---` or `...`) is metadata, not outline."""
    if not lines or lines[0].strip() != "---":
        return lines
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), None)
    return lines[end + 1 :] if end is not None else lines


def _parse(text: str) -> _Parser:
    lines = _without_front_matter(_split_form_feeds(text))
    parser = _Parser(any(_PAGE_BREAK.search(line) for line in lines))
    for line in lines:
        parser.feed(line)
    return parser


def parse_outline(text: str, fallback_title: str = "Dokument") -> list[Section]:
    parser = _parse(text)
    if not parser.sections:
        return [Section("s1", 1, fallback_title, parser.page, parser.preamble)]
    return parser.sections


def parse_with_preamble(text: str) -> tuple[str, list[Section]]:
    """TV-4b (Abweichung vom Generator, Nutzer 15.12.): der Vorspann vor der ersten Überschrift
    und alle Abschnitte (dieselben Kennungen wie :func:`parse_outline`) — für den Volltext im
    Planungsaufruf. Ohne Überschriften ist alles Vorspann."""
    parser = _parse(text)
    return "\n".join(parser.preamble), parser.sections


# --- Rückfall: Überschriften als Baum ---

_NUMBERING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+")


def drop_title_heading(sections: list[Section]) -> list[Section]:
    """Without a lone top heading (the document title) the main sections become level 1; ids
    stay unchanged."""
    if len(sections) < 2:
        return sections
    top = min(s.level for s in sections)
    first = sections[0]
    if first.level == top and all(s.level > top for s in sections[1:]):
        sections = sections[1:]
    shift = min(s.level for s in sections) - 1
    return [replace(s, level=s.level - shift) for s in sections] if shift else sections


def _excluded(title: str, exclude: list[str]) -> bool:
    """A term matches at the start of a word ("Ion" hits "Ionenbindung", not "Funktionen")."""
    low = title.casefold()
    return any(
        term.strip() and re.search(rf"(?<!\w){re.escape(term.strip().casefold())}", low)
        for term in exclude
    )


def outline_mapping(sections: list[tuple[str, Section]], exclude: list[str]) -> list[MappedNode]:
    """Heading hierarchy as mapped nodes (`(ref, section)` pairs in document order); excluded
    branches are skipped."""
    roots: list[MappedNode] = []
    stack: list[tuple[int, MappedNode | None]] = []  # (level, node); None marks an excluded branch
    for ref, section in sections:
        while stack and stack[-1][0] >= section.level:
            stack.pop()
        parent = stack[-1][1] if stack else None
        if (stack and parent is None) or _excluded(section.title, exclude):
            stack.append((section.level, None))
            continue
        node = MappedNode(title=_NUMBERING.sub("", section.title), shorttitle="", section_ids=[ref])
        (parent.children if parent else roots).append(node)
        stack.append((section.level, node))
    return roots
