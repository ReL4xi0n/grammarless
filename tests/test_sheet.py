from conftest import make_xlsx, row

from grammarless.sheet import load_rows


def test_numbers_normalized(xlsx):
    r = load_rows(xlsx)[0]
    assert r.no == 1 and isinstance(r.no, int) and r.beta_no == 20407


def test_blank_beta_no_is_none(xlsx_blank_beta):
    assert load_rows(xlsx_blank_beta)[0].beta_no is None


def test_keywords_split_dedup(xlsx):
    assert load_rows(xlsx)[0].keywords == ["a", "b", "c"]


def test_empty_keywords_cell_gives_empty_list(xlsx_no_kw):
    assert load_rows(xlsx_no_kw)[0].keywords == []


def test_rows_without_number_are_skipped(tmp_path):
    p = make_xlsx(tmp_path / "s.xlsx", [row(), row(no=None), row(no=3)])
    assert [r.no for r in load_rows(p)] == [1, 3]
