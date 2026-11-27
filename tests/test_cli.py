import json
from datetime import datetime

import pytest
from conftest import build_article, make_xlsx, row
from typer.testing import CliRunner

from grammarless.cli import app
from grammarless.store import Store

runner = CliRunner()

CONFIG = """excel_path = "s.xlsx"
db_path = "data/g.db"
output_dir = "output"
old_host = "old.example"
new_host = "new.example"
banned_phrases = ["of course"]
"""


def run(*args):
    return runner.invoke(app, list(args))


def out(result):
    return json.loads(result.stdout)


@pytest.fixture
def env(tmp_path, monkeypatch):
    make_xlsx(tmp_path / "s.xlsx", [
        row(no=1, title="Title One", kw="compost bin, green waste, solar panel",
            old="https://old.example/title-one/"),
        row(no=2, title="Title Two", kw=None, old="https://old.example/title-two/"),
        row(no=3, title="Title Three", old="https://old.example/title-three/"),
    ])
    (tmp_path / "config.toml").write_text(CONFIG)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def status_of(env, no):
    return Store(env / "data" / "g.db").status_of(no)


def read_meta(env, no):
    d = next((env / "output").glob(f"{no:04d}-*"))
    return json.loads((d / "meta.json").read_text(encoding="utf-8"))


def write_article(env, no, md):
    d = next((env / "output").glob(f"{no:04d}-*"))
    (d / "article.md").write_text(md, encoding="utf-8")


def test_next_returns_row_and_marks_in_progress(env):
    nxt = out(run("next"))
    assert nxt["no"] == 1 and nxt["beta_url"] == "https://new.example/title-one/"
    assert nxt["slug"] == "0001-title-one" and "compost bin" in nxt["keywords"]
    assert status_of(env, 1) == "in_progress"
    assert (env / "output" / "0001-title-one" / "meta.json").exists()


def test_next_then_record_pass_marks_done(env):
    no = out(run("next"))["no"]
    res = out(run("record", str(no), "--score", "12", "--flagged", ""))
    assert res["pass"] is True and status_of(env, no) == "done"
    assert read_meta(env, no)["rounds"][0]["score"] == 12.0


def test_fourth_failed_round_marks_needs_review(env):
    no = out(run("next"))["no"]
    for _ in range(4):
        res = out(run("record", str(no), "--score", "40", "--flagged", "p01"))
    assert res["rounds_left"] == 0 and status_of(env, no) == "needs_review"


def test_failed_round_keeps_in_progress_and_counts_down(env):
    no = out(run("next"))["no"]
    res = out(run("record", str(no), "--score", "40", "--flagged", "p01,p03"))
    assert res == {"round": 1, "score": 40.0, "pass": False, "rounds_left": 3}
    assert status_of(env, no) == "in_progress"


def test_next_skips_no_keyword_rows(env):
    run("next")
    run("set-status", "1", "done")
    assert out(run("next"))["no"] == 3 and status_of(env, 2) == "no_keywords"


def test_next_stops_on_measurement_budget(env):
    s = Store(env / "data" / "g.db")
    for i in range(60):
        s.record_round(99, i + 1, 50.0, [], 1000, now=datetime.now())
    r = run("next")
    assert r.exit_code == 3 and out(r)["stop"] == "budget"


def test_next_reports_finished_when_nothing_left(env):
    for no in (1, 2, 3):
        run("set-status", str(no), "skipped", "--reason", "test")
    r = run("next")
    assert r.exit_code == 4 and out(r)["stop"] == "finished"


def test_pick_keywords_writes_meta(env):
    no = out(run("next"))["no"]
    res = out(run("pick-keywords", str(no), "--related", "compost bin|green waste"))
    assert res == {"keywords": ["compost bin", "green waste"], "seed": 1}
    assert read_meta(env, no)["keywords"] == ["compost bin", "green waste"]


def test_meta_json_has_review_notice(env):
    no = out(run("next"))["no"]
    assert "clinician" in read_meta(env, no)["review_notice"]


def test_check_ok_on_good_article(env):
    no = out(run("next"))["no"]
    run("pick-keywords", str(no), "--related", "compost bin|green waste")
    write_article(env, no, build_article())
    r = run("check", str(no))
    assert r.exit_code == 0 and out(r) == {"ok": True, "issues": []}


def test_check_reports_issue_codes(env):
    no = out(run("next"))["no"]
    write_article(env, no, build_article(meta_title="Too short"))
    r = run("check", str(no))
    assert r.exit_code == 1
    assert "meta_title_length" in {i["code"] for i in out(r)["issues"]}


def test_measured_writes_file_and_paragraph_ids(env):
    no = out(run("next"))["no"]
    write_article(env, no, build_article())
    res = out(run("measured", str(no)))
    text = (env / "output" / "0001-title-one" / "measured.txt").read_text(encoding="utf-8")
    assert res["paragraphs"][0]["id"] == "p01" and "https://" not in text


def test_edit_is_recorded(env, tmp_path):
    no = out(run("next"))["no"]
    (tmp_path / "a.txt").write_text("old text", encoding="utf-8")
    (tmp_path / "b.txt").write_text("new text", encoding="utf-8")
    run("edit", str(no), "--round", "1", "--paragraph", "p03", "--rule", "parens",
        "--before-file", "a.txt", "--after-file", "b.txt")
    assert Store(env / "data" / "g.db").edits(no)[0]["after"] == "new text"


def test_status_summary(env):
    run("next")
    res = out(run("status"))
    assert res["statuses"] == {"in_progress": 1}
    assert res["measurements_left_today"] == 60 and res["articles_left_today"] == 10


def test_rebuild_db_restores_from_meta(env):
    no = out(run("next"))["no"]
    run("record", str(no), "--score", "12", "--flagged", "")
    (env / "data" / "g.db").unlink()
    out(run("rebuild-db"))
    assert status_of(env, no) == "done"
    assert Store(env / "data" / "g.db").rounds(no)[0]["score"] == 12.0


def test_images_command_stores_results_in_meta(env, monkeypatch):
    import grammarless.cli as cli_mod
    calls = {}

    def fake(urls, page_url, dest, client=None):
        calls.update(urls=urls, page_url=page_url, dest=dest)
        return [{"url": urls[0], "file": "images/img01.jpg", "ok": True, "error": None}]

    monkeypatch.setattr(cli_mod, "download_images", fake)
    no = out(run("next"))["no"]
    (env / "urls.txt").write_text("/a.jpg\n\n", encoding="utf-8")
    res = out(run("images", str(no), "--urls-file", "urls.txt"))
    assert calls["urls"] == ["/a.jpg"] and calls["page_url"] == "https://new.example/title-one/"
    assert calls["dest"] == env / "output" / "0001-title-one" / "images"
    assert res[0]["ok"] and read_meta(env, no)["images"][0]["file"] == "images/img01.jpg"


def test_package_writes_docx_and_meta_fields(env):
    from conftest import META_TITLE
    no = out(run("next"))["no"]
    write_article(env, no, build_article())
    res = out(run("package", str(no)))
    assert (env / "output" / "0001-title-one" / "article.docx").exists()
    assert res["docx"].endswith("article.docx")
    assert read_meta(env, no)["meta_title"] == META_TITLE


def test_record_refused_when_article_already_done(env):
    no = out(run("next"))["no"]
    run("record", str(no), "--score", "12")
    r = run("record", str(no), "--score", "40")
    assert r.exit_code == 1 and "error" in out(r)
    assert status_of(env, no) == "done"


def test_record_refused_for_article_never_started(env):
    r = run("record", "3", "--score", "40")
    assert r.exit_code == 1 and status_of(env, 3) is None


def test_bad_host_row_is_skipped_not_looping(tmp_path, monkeypatch):
    make_xlsx(tmp_path / "s.xlsx", [
        row(no=1, title="Bad Host", old="http://www.other.example/x/"),
        row(no=2, title="Good", old="https://old.example/good/"),
    ])
    (tmp_path / "config.toml").write_text(CONFIG)
    monkeypatch.chdir(tmp_path)
    assert out(run("next"))["no"] == 2
    assert Store(tmp_path / "data" / "g.db").status_of(1) == "skipped"
