"""Editorial checks a draft must pass before it is measured."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from grammarless.article import (Article, Section, is_image, is_references, is_table,
                                 measured_text, table_rows)
from grammarless.config import Config

WH_WORDS = frozenset({"what", "why", "how", "when", "where", "who", "which"})
YES_NO_STARTS = frozenset({"is", "are", "can", "could", "does", "do", "will", "should", "has", "have"})

INTRO_WORDS = (60, 100)
CONTENT_H2 = (4, 7)
TABLE_ROWS = (3, 6)
TABLE_MAX_COLS = 4
FAQ_COUNT = (4, 6)
FAQ_ANSWER_WORDS = (25, 70)
ARTICLE_WORDS = (1000, 1600)
META_TITLE_LEN = 60
META_DESC_LEN = 160

_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")
_LABEL = re.compile(r"^\s*H[1-6]\b", re.MULTILINE)
_BRACKET = re.compile(r"\[\d+\]")
_LINK = re.compile(r"https?://|\bdoi\b", re.IGNORECASE)


@dataclass(frozen=True)
class Issue:
    code: str
    message: str


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", t).strip().lower()


def word_count(text: str) -> int:
    return len(_WORD.findall(text))


def _first_word(text: str) -> str:
    m = _WORD.search(text)
    return m.group(0).lower() if m else ""


def _is_faq(s: Section) -> bool:
    h = s.heading.lower()
    return s.level == 2 and ("frequently asked questions" in h or re.search(r"\bfaqs?\b", h) is not None)


def _prose(blocks: list[str]) -> str:
    return " ".join(b for b in blocks if not is_image(b) and not is_table(b))


def _phrase_re(phrase: str, suffix: str = "") -> re.Pattern:
    return re.compile(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + suffix + r"(?![a-z0-9])")


def validate(a: Article, keywords: list[str], cfg: Config) -> list[Issue]:
    issues: list[Issue] = []

    def add(code: str, message: str) -> None:
        issues.append(Issue(code, message))

    # Headings
    if a.h1_count != 1:
        add("h1_count", f"Expected exactly one H1, found {a.h1_count}")
    if _LABEL.search(a.body):
        add("heading_label_text", "A line starts with a literal 'H1/H2/H3' label")
    for h in ([a.h1] if a.h1 else []) + [s.heading for s in a.sections]:
        if _first_word(h) in WH_WORDS:
            add("wh_heading", f"Heading starts with a wh-word: {h!r}")

    # Intro
    n = word_count(_prose(a.intro))
    if not INTRO_WORDS[0] <= n <= INTRO_WORDS[1]:
        add("intro_length", f"Intro has {n} words, expected {INTRO_WORDS[0]}-{INTRO_WORDS[1]}")

    # H2 roles
    h2 = [(i, s) for i, s in enumerate(a.sections) if s.level == 2]
    ref_idx = next((i for i, s in h2 if is_references(s)), None)
    faq_idx = next((i for i, s in h2 if _is_faq(s)), None)
    before_refs = [i for i, _ in h2 if ref_idx is not None and i < ref_idx]
    next_idx = before_refs[-1] if before_refs and before_refs[-1] != faq_idx else None
    content = [s for i, s in h2 if i not in (ref_idx, faq_idx, next_idx)]
    if not CONTENT_H2[0] <= len(content) <= CONTENT_H2[1]:
        add("h2_count", f"{len(content)} content H2 sections, expected {CONTENT_H2[0]}-{CONTENT_H2[1]}")
    if next_idx is None:
        add("next_step_missing", "No next-step H2 directly before References")

    # Tables
    tables = [b for s in a.sections for b in s.blocks if is_table(b)] + [b for b in a.intro if is_table(b)]
    if len(tables) > 1:
        add("table_count", f"{len(tables)} tables, expected at most 1")
    for t in tables:
        rows = table_rows(t)
        data, cols = len(rows) - 1, max((len(r) for r in rows), default=0)
        if not TABLE_ROWS[0] <= data <= TABLE_ROWS[1] or cols > TABLE_MAX_COLS:
            add("table_shape", f"Table has {data} data rows and {cols} columns")

    # FAQ
    if faq_idx is None:
        add("faq_missing", "No FAQ H2 section")
    else:
        qs: list[Section] = []
        for s in a.sections[faq_idx + 1:]:
            if s.level <= 2:
                break
            if s.level == 3:
                qs.append(s)
        if not FAQ_COUNT[0] <= len(qs) <= FAQ_COUNT[1]:
            add("faq_count", f"{len(qs)} FAQ questions, expected {FAQ_COUNT[0]}-{FAQ_COUNT[1]}")
        for q in qs:
            if _first_word(q.heading) not in YES_NO_STARTS or not q.heading.rstrip().endswith("?"):
                add("faq_not_yes_no", f"FAQ heading is not a yes/no question: {q.heading!r}")
            answer = _prose(q.blocks)
            w = word_count(answer)
            if not FAQ_ANSWER_WORDS[0] <= w <= FAQ_ANSWER_WORDS[1]:
                add("faq_answer_length", f"Answer to {q.heading!r} has {w} words")
            if re.match(r"\s*(yes|no)\b[.!,]", answer, re.IGNORECASE):
                add("faq_yes_no_opener", f"Answer to {q.heading!r} opens with Yes/No")

    # References
    refs = a.sections[ref_idx].blocks if ref_idx is not None else []
    if not refs:
        add("references_missing", "No References section with entries")
    for r in refs:
        if not _LINK.search(r):
            add("reference_no_link", f"Reference without URL or DOI: {r[:80]!r}")
        low = r.lower()
        for d in cfg.competitor_domains:
            if d.lower() in low:
                add("competitor_source", f"Competitor source {d!r} cited")

    # Body text rules
    if _BRACKET.search(a.body):
        add("bracket_marker", "Bracketed reference marker like [1] found")
    if "on this page" in normalize(a.body):
        add("on_this_page", "'On this page' text found")

    # Meta
    title = unicodedata.normalize("NFC", a.meta.get("meta_title", ""))
    desc = unicodedata.normalize("NFC", a.meta.get("meta_description", ""))
    if len(title) != META_TITLE_LEN:
        add("meta_title_length", f"Meta title is {len(title)} characters, expected {META_TITLE_LEN}")
    if len(desc) != META_DESC_LEN:
        add("meta_description_length", f"Meta description is {len(desc)} characters, expected {META_DESC_LEN}")

    # Measured-text rules
    text = measured_text(a)
    norm = normalize(text)
    n = word_count(text)
    if not ARTICLE_WORDS[0] <= n <= ARTICLE_WORDS[1]:
        add("word_count", f"Article has {n} words, expected {ARTICLE_WORDS[0]}-{ARTICLE_WORDS[1]}")
    noted = {normalize(k) for k in a.keyword_notes}
    for kw in keywords:
        k = normalize(kw)
        if k not in norm and k not in noted:
            add("keyword_missing", f"Keyword not used: {kw!r}")
    for p in cfg.banned_phrases:
        if _phrase_re(normalize(p)).search(norm):
            add("banned_phrase", f"Banned phrase: {p!r}")
    for w in cfg.uk_spellings:
        if _phrase_re(normalize(w), r"(?:s|d)?").search(norm):
            add("uk_spelling", f"UK spelling: {w!r}")
    return issues
