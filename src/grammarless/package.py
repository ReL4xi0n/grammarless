"""Render a parsed article as a .docx that opens cleanly in Google Docs."""

from __future__ import annotations

import re
from pathlib import Path

import docx
from docx.image.exceptions import UnrecognizedImageError
from docx.shared import Inches

from grammarless.article import Article, clean_inline, is_image, is_table, table_rows

_IMAGE_SRC = re.compile(r"^!\[([^\]]*)\]\(([^)]*)\)")
_NUMBERED = re.compile(r"^\d+\.\s+")
_BULLET = re.compile(r"^[-*]\s+")
_clean = clean_inline


def _add_block(doc, block: str, article_dir: Path) -> None:
    if is_image(block):
        m = _IMAGE_SRC.match(block.strip())
        src = article_dir / m.group(2)
        if src.is_file():
            try:
                doc.add_picture(str(src), width=Inches(6))
            except (UnrecognizedImageError, ZeroDivisionError, ValueError):
                doc.add_paragraph(f"[image unsupported: {m.group(2)}]")
        else:
            doc.add_paragraph(f"[image missing: {m.group(2)}]")
        return
    if is_table(block):
        rows = table_rows(block)
        cols = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=cols)
        t.style = "Table Grid"
        for i, r in enumerate(rows):
            for j, cell in enumerate(r):
                t.cell(i, j).text = _clean(cell)
        return
    if _NUMBERED.match(block):
        doc.add_paragraph(_clean(_NUMBERED.sub("", block)), style="List Number")
    elif _BULLET.match(block):
        doc.add_paragraph(_clean(_BULLET.sub("", block)), style="List Bullet")
    else:
        doc.add_paragraph(_clean(block))


def build_docx(a: Article, article_dir: Path, out_path: Path) -> None:
    doc = docx.Document()
    if a.h1:
        doc.add_heading(clean_inline(a.h1), level=1)
    for b in a.intro:
        _add_block(doc, b, article_dir)
    for s in a.sections:
        doc.add_heading(clean_inline(s.heading), level=min(s.level, 9))
        for b in s.blocks:
            _add_block(doc, b, article_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
