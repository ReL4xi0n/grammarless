from pathlib import Path

import openpyxl
import pytest

HEADER = ["No", "Cat", "Keywords", "CatNo", "Title", "Type", "DocUrl", "OldUrl", "BetaNo"]


def make_xlsx(path: Path, rows: list[list]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def row(no="1.0", cat="Cat A", kw="a, b ,, a,c", title="Title One",
        old="https://old.example/title-one/", beta=20407.0):
    return [no, cat, kw, "1.0", title, "Google Doc", "https://docs.example/d", old, beta]


@pytest.fixture
def xlsx(tmp_path):
    return make_xlsx(tmp_path / "s.xlsx", [row()])


@pytest.fixture
def xlsx_blank_beta(tmp_path):
    return make_xlsx(tmp_path / "s.xlsx", [row(beta=None)])


@pytest.fixture
def xlsx_no_kw(tmp_path):
    return make_xlsx(tmp_path / "s.xlsx", [row(kw=None)])
