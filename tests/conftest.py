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


# ---------- article fixtures (generic, non-medical) ----------
from grammarless.config import Config

META_TITLE = "Home Composting Basics for Small Yards and Shared Garden Use"  # 60
META_DESC = ("A plain guide to home composting that covers picking a compost bin, mixing green waste "
             "with brown material and keeping the pile moist through all of the seasons")  # 160

_POOL = [
    "A compost bin placed in partial shade will hold moisture longer and the material inside tends to break down at a steady pace.",
    "Kitchen scraps and grass clippings count as green waste and they bring nitrogen into the pile so the microbes have enough to work with.",
    "Dry leaves and shredded cardboard add carbon and they also keep the mix loose enough for air to move through it.",
    "Turning the pile with a fork every week or two lets oxygen reach the middle and this keeps the smell mild.",
    "Many households start with a small plastic bin and later move on to a larger wooden frame once the habit is settled.",
    "The local recycling center in many towns hands out bins at a reduced price and this is a common way people get started.",
    "A gardener's own notes on what went into the pile and when it was turned are a useful record for the next season.",
    "Finished compost looks dark and crumbly and it smells like soil after rain, and it can then be spread over beds and borders.",
]


def words_para(n: int, start: int = 0) -> str:
    out, i = [], start
    while len(" ".join(out).split()) < n:
        out.append(_POOL[i % len(_POOL)])
        i += 1
    return " ".join(out)


def build_article(meta_title: str = META_TITLE, meta_desc: str = META_DESC, notes: str = "") -> str:
    fm = f"---\nmeta_title: {meta_title}\nmeta_description: {meta_desc}\n{notes}---\n"
    sections = ["Choosing a Bin", "Balancing Green Waste and Brown Material",
                "Keeping the Pile Moist", "Using Finished Compost"]
    body = ["# Home Composting Basics", words_para(70, 0)]
    for k, h in enumerate(sections):
        body += [f"## {h}", words_para(110, k + 1), words_para(110, k + 3)]
        if k == 1:
            body.append("\n".join(["| Material | Type | Note |", "|---|---|---|",
                                   "| Grass | Green | Wet |", "| Leaves | Brown | Dry |",
                                   "| Scraps | Green | Mixed |"]))
    body.append("## Frequently Asked Questions")
    for q in ["Is compost safe around pets?", "Can a compost bin smell bad?",
              "Does compost need turning?", "Will compost attract pests?"]:
        body += [f"### {q}", words_para(35, len(q))]
    body += ["## Getting Help From a Local Garden Group", words_para(60, 2),
             "## References",
             "1. Example Org. Composting at Home. 2024. https://example.org/composting",
             "2. Sample Society. Soil Health Notes. 2023. doi:10.1000/xyz123"]
    return fm + "\n\n".join(body) + "\n"


@pytest.fixture
def good() -> str:
    return build_article()


@pytest.fixture
def cfg(tmp_path) -> Config:
    return Config(excel_path=tmp_path / "s.xlsx", db_path=tmp_path / "g.db", output_dir=tmp_path / "out",
                  banned_phrases=("of course",), uk_spellings=("centre",),
                  competitor_domains=("mayoclinic.org",))
