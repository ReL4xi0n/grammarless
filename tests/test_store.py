from datetime import datetime

import pytest

from grammarless.sheet import Row
from grammarless.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data" / "g.db")


@pytest.fixture
def rows():
    return [
        Row(1, "C", ["a"], "T1", "u1", None),
        Row(2, "C", [], "T2", "u2", None),
        Row(3, "C", ["b"], "T3", "u3", None),
        Row(4, "C", ["c"], "T4", "u4", None),
    ]


def test_next_row_skips_finished_and_marks_no_keywords(store, rows):
    store.set_status(1, "done")
    assert store.next_row(rows) == rows[2]
    assert store.status_of(2) == "no_keywords"


def test_blocked_row_resumes_first(store, rows):
    store.set_status(4, "blocked", "grammarly session lost")
    assert store.next_row(rows) == rows[3]


def test_in_progress_row_resumes_first(store, rows):
    store.set_status(3, "in_progress")
    assert store.next_row(rows) == rows[2]


def test_next_row_none_when_all_finished(store, rows):
    for r in rows:
        store.set_status(r.no, "skipped")
    assert store.next_row(rows) is None


def test_measurements_today_rolls_over_at_local_midnight(store):
    store.record_round(1, 1, 40.0, ["p02"], 1200, now=datetime(2026, 11, 27, 23, 59))
    assert store.measurements_today(datetime(2026, 11, 28, 0, 1)) == 0
    assert store.measurements_today(datetime(2026, 11, 27, 12, 0)) == 1


def test_articles_finished_today_counts_done_and_needs_review(store):
    day = datetime(2026, 11, 27, 10, 0)
    store.set_status(1, "done", now=day)
    store.set_status(2, "needs_review", now=day)
    store.set_status(3, "skipped", now=day)
    assert store.articles_finished_today(day) == 2
    assert store.articles_finished_today(datetime(2026, 11, 28, 10, 0)) == 0


def test_rounds_roundtrip_flagged(store):
    store.record_round(5, 1, 22.5, ["p01", "p07"], 1100)
    r = store.rounds(5)[0]
    assert r["flagged"] == ["p01", "p07"] and r["score"] == 22.5 and r["round_no"] == 1


def test_record_edit_persists(store):
    store.record_edit(5, 1, "p03", "parentheses-for-definitions", "before", "after")
    assert store.edits(5) == [{"round_no": 1, "paragraph_id": "p03",
                               "rule": "parentheses-for-definitions", "before": "before", "after": "after"}]


def test_summary_counts(store):
    store.set_status(1, "done")
    store.set_status(2, "needs_review")
    assert store.summary() == {"done": 1, "needs_review": 1}


def test_state_survives_reopen(tmp_path):
    p = tmp_path / "g.db"
    Store(p).set_status(7, "done")
    assert Store(p).status_of(7) == "done"
