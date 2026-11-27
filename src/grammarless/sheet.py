"""Read the content sheet (first worksheet, columns by position)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import openpyxl

# Column positions in the sheet header.
_NO, _CATEGORY, _KEYWORDS, _TITLE, _OLD_URL, _BETA_NO = 0, 1, 2, 4, 7, 8


@dataclass(frozen=True)
class Row:
    no: int
    category: str
    keywords: list[str]
    title: str
    old_url: str
    beta_no: int | None


def _to_int(value) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    return int(float(value))


def _split_keywords(value) -> list[str]:
    if not value:
        return []
    seen: dict[str, None] = {}
    for part in str(value).split(","):
        kw = part.strip()
        if kw and kw not in seen:
            seen[kw] = None
    return list(seen)


def _cell(r: tuple, i: int):
    return r[i] if i < len(r) else None


def load_rows(path: Path) -> list[Row]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        out: list[Row] = []
        for r in wb.worksheets[0].iter_rows(min_row=2, values_only=True):
            no = _to_int(_cell(r, _NO))
            if no is None:
                continue
            out.append(Row(
                no=no,
                category=str(_cell(r, _CATEGORY) or "").strip(),
                keywords=_split_keywords(_cell(r, _KEYWORDS)),
                title=str(_cell(r, _TITLE) or "").strip(),
                old_url=str(_cell(r, _OLD_URL) or "").strip(),
                beta_no=_to_int(_cell(r, _BETA_NO)),
            ))
        return out
    finally:
        wb.close()
