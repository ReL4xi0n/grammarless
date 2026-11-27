"""SQLite state: article statuses, score rounds, paragraph edits. Single source of truth."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Literal

from grammarless.sheet import Row

Status = Literal["in_progress", "done", "needs_review", "skipped", "no_keywords", "blocked"]
FINISHED: frozenset[str] = frozenset({"done", "needs_review", "skipped", "no_keywords"})
RESUMABLE: frozenset[str] = frozenset({"blocked", "in_progress"})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    no INTEGER PRIMARY KEY, status TEXT NOT NULL, reason TEXT, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rounds (
    no INTEGER NOT NULL, round_no INTEGER NOT NULL, score REAL NOT NULL,
    flagged_json TEXT NOT NULL, word_count INTEGER NOT NULL, measured_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS paragraph_edits (
    no INTEGER NOT NULL, round_no INTEGER NOT NULL, paragraph_id TEXT NOT NULL,
    rule TEXT, before TEXT NOT NULL, after TEXT NOT NULL);
"""


def _ts(now: datetime | None) -> str:
    return (now or datetime.now()).isoformat(timespec="seconds")


def _day(now: datetime) -> str:
    return now.date().isoformat()


class Store:
    def __init__(self, db_path: Path) -> None:
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(db_path)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    def set_status(self, no: int, status: Status, reason: str | None = None,
                   now: datetime | None = None) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO articles(no, status, reason, updated_at) VALUES (?,?,?,?) "
                "ON CONFLICT(no) DO UPDATE SET status=excluded.status, reason=excluded.reason, "
                "updated_at=excluded.updated_at",
                (no, status, reason, _ts(now)))

    def status_of(self, no: int) -> Status | None:
        r = self._db.execute("SELECT status FROM articles WHERE no=?", (no,)).fetchone()
        return r["status"] if r else None

    def next_row(self, rows: list[Row]) -> Row | None:
        statuses = {r["no"]: r["status"] for r in self._db.execute("SELECT no, status FROM articles")}
        for row in rows:
            if statuses.get(row.no) in RESUMABLE:
                return row
        for row in rows:
            if row.no in statuses:
                continue
            if not row.keywords:
                self.set_status(row.no, "no_keywords")
                continue
            return row
        return None

    def record_round(self, no: int, round_no: int, score: float, flagged: list[str],
                     word_count: int, now: datetime | None = None) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO rounds VALUES (?,?,?,?,?,?)",
                (no, round_no, score, json.dumps(flagged), word_count, _ts(now)))

    def rounds(self, no: int) -> list[dict]:
        cur = self._db.execute(
            "SELECT round_no, score, flagged_json, word_count, measured_at FROM rounds "
            "WHERE no=? ORDER BY round_no", (no,))
        return [{"round_no": r["round_no"], "score": r["score"], "flagged": json.loads(r["flagged_json"]),
                 "word_count": r["word_count"], "measured_at": r["measured_at"]} for r in cur]

    def record_edit(self, no: int, round_no: int, paragraph_id: str, rule: str | None,
                    before: str, after: str) -> None:
        with self._db:
            self._db.execute("INSERT INTO paragraph_edits VALUES (?,?,?,?,?,?)",
                             (no, round_no, paragraph_id, rule, before, after))

    def edits(self, no: int) -> list[dict]:
        cur = self._db.execute(
            "SELECT round_no, paragraph_id, rule, before, after FROM paragraph_edits "
            "WHERE no=? ORDER BY rowid", (no,))
        return [dict(r) for r in cur]

    def measurements_today(self, now: datetime) -> int:
        return self._db.execute(
            "SELECT COUNT(*) FROM rounds WHERE substr(measured_at,1,10)=?", (_day(now),)).fetchone()[0]

    def articles_finished_today(self, now: datetime) -> int:
        return self._db.execute(
            "SELECT COUNT(*) FROM articles WHERE status IN ('done','needs_review') "
            "AND substr(updated_at,1,10)=?", (_day(now),)).fetchone()[0]

    def summary(self) -> dict[str, int]:
        cur = self._db.execute("SELECT status, COUNT(*) AS n FROM articles GROUP BY status")
        return {r["status"]: r["n"] for r in cur}
