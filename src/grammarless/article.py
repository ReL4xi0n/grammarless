"""Parse the markdown draft format and extract the text that gets measured."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LIST_ITEM = re.compile(r"^(\d+\.|[-*])\s+")
_IMAGE = re.compile(r"^!\[[^\]]*\]\([^)]*\)\s*$")
_REFS = re.compile(r"^(references|sources|bibliography)\b", re.IGNORECASE)
_MD_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\([^)]*\)")
_MD_STRONG = re.compile(r"(\*\*|__)(.+?)\1")
_MD_EM = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
_LIST_MARK = re.compile(r"^(\d+\.|[-*])\s+")


def clean_inline(text: str) -> str:
    """Strip inline markdown: links -> link text, bold/italic markers removed, newlines joined."""
    t = _MD_LINK.sub(r"\1", text)
    t = _MD_STRONG.sub(r"\2", t)
    t = _MD_EM.sub(r"\1", t)
    return t.replace("\n", " ")


@dataclass
class Section:
    level: int
    heading: str
    blocks: list[str] = field(default_factory=list)


@dataclass
class Article:
    meta: dict[str, str]
    keyword_notes: dict[str, str]
    h1: str | None
    h1_count: int
    intro: list[str]
    sections: list[Section]
    raw: str
    body: str = ""


def is_image(block: str) -> bool:
    return bool(_IMAGE.match(block.strip()))


def is_table(block: str) -> bool:
    return block.lstrip().startswith("|")


def table_rows(block: str) -> list[list[str]]:
    """Rows of a markdown table, separator row dropped, header row kept first."""
    rows = []
    for line in block.splitlines():
        line = line.strip()
        if not line or set(line) <= set("|-: "):
            continue
        rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


def _split_front_matter(md: str) -> tuple[dict[str, str], dict[str, str], str]:
    meta: dict[str, str] = {}
    notes: dict[str, str] = {}
    text = md.lstrip("﻿")
    if not text.startswith("---"):
        return meta, notes, text
    lines = text.splitlines()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return meta, notes, text
    in_notes = False
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line.startswith("  ") and in_notes:
            k, _, v = line.strip().partition(":")
            notes[k.strip()] = v.strip().strip('"').strip("'")
            continue
        k, _, v = line.partition(":")
        in_notes = k.strip() == "keyword_notes"
        if not in_notes:
            meta[k.strip()] = v.strip()
    return meta, notes, "\n".join(lines[end + 1:])


def _blocks(lines: list[str]) -> list[str]:
    """Group body lines into blocks: paragraphs, whole tables, single list items, single images."""
    blocks: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            blocks.append("\n".join(buf).strip())
            buf.clear()

    for line in lines:
        s = line.strip()
        if not s:
            flush()
        elif _LIST_ITEM.match(s) or is_image(s):
            flush()
            blocks.append(s)
        elif s.startswith("|"):
            if buf and not buf[-1].lstrip().startswith("|"):
                flush()
            buf.append(s)
        else:
            if buf and buf[-1].lstrip().startswith("|"):
                flush()
            buf.append(s)
    flush()
    return [b for b in blocks if b]


def parse_article(md: str) -> Article:
    meta, notes, body = _split_front_matter(md)
    h1: str | None = None
    h1_count = 0
    intro_lines: list[str] = []
    sections: list[Section] = []
    pending: list[str] = []

    def close() -> None:
        target = sections[-1].blocks if sections else None
        if target is None:
            intro_lines.extend(pending)
        else:
            target.extend(_blocks(pending))
        pending.clear()

    for line in body.splitlines():
        m = _HEADING.match(line.strip())
        if m:
            close()
            level, text = len(m.group(1)), m.group(2)
            if level == 1:
                h1_count += 1
                if h1 is None:
                    h1 = text
                    continue
            sections.append(Section(level, text))
        else:
            pending.append(line)
    close()
    return Article(meta=meta, keyword_notes=notes, h1=h1, h1_count=h1_count,
                   intro=_blocks(intro_lines), sections=sections, raw=md, body=body)


def is_references(section: Section) -> bool:
    heading = clean_inline(section.heading).strip().strip("*_ ")
    return section.level == 2 and bool(_REFS.match(heading))


def _block_text(block: str) -> str | None:
    if is_image(block):
        return None
    if is_table(block):
        return "\n".join(" ".join(clean_inline(c) for c in r) for r in table_rows(block))
    return clean_inline(_LIST_MARK.sub("", block))


def measured_paragraphs(a: Article) -> list[tuple[str, str]]:
    texts: list[str] = []
    if a.h1:
        texts.append(clean_inline(a.h1))
    texts += [t for b in a.intro if (t := _block_text(b))]
    for s in a.sections:
        if is_references(s):
            break
        texts.append(clean_inline(s.heading))
        texts += [t for b in s.blocks if (t := _block_text(b))]
    return [(f"p{i:02d}", t) for i, t in enumerate(texts, start=1)]


def measured_text(a: Article) -> str:
    return "\n\n".join(t for _, t in measured_paragraphs(a))
