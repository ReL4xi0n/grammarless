"""Command-line entry point. Every command prints one JSON document."""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

import typer

from grammarless.article import measured_paragraphs, measured_text, parse_article
from grammarless.config import Config, load_config
from grammarless.images import download_images
from grammarless.keywords import pick_keywords
from grammarless.package import build_docx
from grammarless.sheet import Row, load_rows
from grammarless.store import Store
from grammarless.urls import slugify, to_beta_url
from grammarless.validate import validate, word_count

app = typer.Typer(no_args_is_help=True, add_completion=False)

REVIEW_NOTICE = ("Requires review by a qualified clinician and the legal/compliance team "
                 "before publication.")
EXIT_ISSUES, EXIT_BUDGET, EXIT_FINISHED = 1, 3, 4


@app.callback()
def main() -> None:
    """Helpers for a detector-gated article pipeline."""


# ---------- helpers ----------

def _emit(data: dict | list, code: int = 0) -> None:
    typer.echo(json.dumps(data, ensure_ascii=False))
    if code:
        raise typer.Exit(code)


def _cfg() -> Config:
    return load_config(Path("config.toml"))


@contextmanager
def _store(cfg: Config) -> Iterator[Store]:
    s = Store(cfg.db_path)
    try:
        yield s
    finally:
        s.close()


def _row(cfg: Config, no: int) -> Row:
    for r in load_rows(cfg.excel_path):
        if r.no == no:
            return r
    raise typer.BadParameter(f"No row {no} in sheet")


def _article_dir(cfg: Config, row: Row) -> Path:
    return cfg.output_dir / slugify(row.no, row.title)


def _load_meta(d: Path) -> dict:
    p = d / "meta.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save_meta(d: Path, meta: dict) -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def _update_meta(d: Path, **fields) -> dict:
    meta = _load_meta(d)
    meta.update(fields)
    _save_meta(d, meta)
    return meta


def _read_article(d: Path):
    p = d / "article.md"
    if not p.exists():
        raise typer.BadParameter(f"Missing {p}")
    return parse_article(p.read_text(encoding="utf-8"))


# ---------- commands ----------

@app.command("next")
def next_cmd() -> None:
    """Take the next unfinished row (resumes blocked/in-progress first)."""
    cfg = _cfg()
    now = datetime.now()
    with _store(cfg) as s:
        arts, meas = s.articles_finished_today(now), s.measurements_today(now)
        if arts >= cfg.max_articles_per_day or meas >= cfg.max_measurements_per_day:
            _emit({"stop": "budget", "articles_today": arts, "measurements_today": meas}, EXIT_BUDGET)
        rows = load_rows(cfg.excel_path)
        while True:
            row = s.next_row(rows)
            if row is None:
                _emit({"stop": "finished", "summary": s.summary()}, EXIT_FINISHED)
            try:
                beta = to_beta_url(row.old_url, cfg.old_host, cfg.new_host)
                break
            except ValueError as e:
                s.set_status(row.no, "skipped", f"bad old url: {e}")
        s.set_status(row.no, "in_progress")
    slug = slugify(row.no, row.title)
    d = cfg.output_dir / slug
    meta = _load_meta(d)
    base = {"no": row.no, "title": row.title, "category": row.category, "slug": slug,
            "old_url": row.old_url, "beta_url": beta, "status": "in_progress",
            "review_notice": REVIEW_NOTICE}
    meta = {"keywords": [], "seed": None, "sources": [], "notes": [], "rounds": [], **meta, **base}
    _save_meta(d, meta)
    _emit({"no": row.no, "category": row.category, "title": row.title, "old_url": row.old_url,
           "beta_url": beta, "slug": slug, "keywords": row.keywords,
           "rounds_done": len(meta["rounds"])})


@app.command("pick-keywords")
def pick_keywords_cmd(no: int, related: str = typer.Option(..., help="Related keywords separated by |"),
                      seed: int | None = None) -> None:
    cfg = _cfg()
    row = _row(cfg, no)
    seed = no if seed is None else seed
    kws = pick_keywords([k.strip() for k in related.split("|") if k.strip()], seed, cfg.keywords_per_article)
    _update_meta(_article_dir(cfg, row), keywords=kws, seed=seed)
    _emit({"keywords": kws, "seed": seed})


@app.command("check")
def check_cmd(no: int) -> None:
    cfg = _cfg()
    d = _article_dir(cfg, _row(cfg, no))
    issues = validate(_read_article(d), _load_meta(d).get("keywords", []), cfg)
    _emit({"ok": not issues, "issues": [{"code": i.code, "message": i.message} for i in issues]},
          EXIT_ISSUES if issues else 0)


@app.command("measured")
def measured_cmd(no: int) -> None:
    cfg = _cfg()
    d = _article_dir(cfg, _row(cfg, no))
    a = _read_article(d)
    p = d / "measured.txt"
    p.write_text(measured_text(a), encoding="utf-8")
    _emit({"path": str(p), "paragraphs": [{"id": i, "text": t} for i, t in measured_paragraphs(a)]})


@app.command("record")
def record_cmd(no: int, score: float = typer.Option(...),
               flagged: str = typer.Option("", help="Comma-separated paragraph ids")) -> None:
    cfg = _cfg()
    row = _row(cfg, no)
    d = _article_dir(cfg, row)
    ids = [f.strip() for f in flagged.split(",") if f.strip()]
    wc = word_count(measured_text(_read_article(d))) if (d / "article.md").exists() else 0
    with _store(cfg) as s:
        current = s.status_of(no)
        if current != "in_progress":
            _emit({"error": f"article {no} is {current or 'not started'}; record needs in_progress"},
                  EXIT_ISSUES)
        round_no = len(s.rounds(no)) + 1
        s.record_round(no, round_no, score, ids, wc)
        passed = score <= cfg.target_score
        left = 0 if passed else max(cfg.max_rounds - round_no, 0)
        status = "done" if passed else ("needs_review" if left == 0 else "in_progress")
        s.set_status(no, status)
    meta = _load_meta(d)
    rounds = meta.get("rounds", []) + [{"round": round_no, "score": score, "flagged": ids,
                                         "word_count": wc, "measured_at": datetime.now().isoformat(timespec="seconds")}]
    _update_meta(d, rounds=rounds, status=status)
    _emit({"round": round_no, "score": score, "pass": passed, "rounds_left": left})


@app.command("images")
def images_cmd(no: int, urls_file: Path = typer.Option(..., help="One image URL per line")) -> None:
    """Download images from the beta page into <article>/images/."""
    cfg = _cfg()
    row = _row(cfg, no)
    d = _article_dir(cfg, row)
    urls = [u.strip() for u in urls_file.read_text(encoding="utf-8").splitlines() if u.strip()]
    page = to_beta_url(row.old_url, cfg.old_host, cfg.new_host)
    results = download_images(urls, page, d / "images")
    _update_meta(d, images=results)
    _emit(results)


@app.command("package")
def package_cmd(no: int) -> None:
    """Write article.docx and copy meta title/description into meta.json."""
    cfg = _cfg()
    d = _article_dir(cfg, _row(cfg, no))
    a = _read_article(d)
    out_path = d / "article.docx"
    build_docx(a, d, out_path)
    _update_meta(d, meta_title=a.meta.get("meta_title", ""), meta_description=a.meta.get("meta_description", ""))
    _emit({"docx": str(out_path)})


@app.command("edit")
def edit_cmd(no: int, round_no: int = typer.Option(..., "--round"), paragraph: str = typer.Option(...),
             rule: str | None = typer.Option(None), before_file: Path = typer.Option(...),
             after_file: Path = typer.Option(...)) -> None:
    cfg = _cfg()
    with _store(cfg) as s:
        s.record_edit(no, round_no, paragraph, rule, before_file.read_text(encoding="utf-8"),
                      after_file.read_text(encoding="utf-8"))
    _emit({"recorded": True})


@app.command("set-status")
def set_status_cmd(no: int, status: str, reason: str | None = typer.Option(None)) -> None:
    allowed = {"in_progress", "done", "needs_review", "skipped", "no_keywords", "blocked"}
    if status not in allowed:
        raise typer.BadParameter(f"status must be one of {sorted(allowed)}")
    cfg = _cfg()
    with _store(cfg) as s:
        s.set_status(no, status, reason)  # type: ignore[arg-type]
    d = _article_dir(cfg, _row(cfg, no))
    if d.exists():
        _update_meta(d, status=status, status_reason=reason)
    _emit({"no": no, "status": status, "reason": reason})


@app.command("status")
def status_cmd() -> None:
    cfg = _cfg()
    now = datetime.now()
    with _store(cfg) as s:
        _emit({"statuses": s.summary(),
               "articles_left_today": max(cfg.max_articles_per_day - s.articles_finished_today(now), 0),
               "measurements_left_today": max(cfg.max_measurements_per_day - s.measurements_today(now), 0)})


@app.command("rebuild-db")
def rebuild_db_cmd() -> None:
    """Restore statuses and rounds from output/*/meta.json."""
    cfg = _cfg()
    restored = 0
    with _store(cfg) as s:
        for p in sorted(cfg.output_dir.glob("*/meta.json")):
            meta = json.loads(p.read_text(encoding="utf-8"))
            no = meta.get("no")
            if no is None:
                continue
            if not s.rounds(no):
                for r in meta.get("rounds", []):
                    s.record_round(no, r["round"], r["score"], r.get("flagged", []), r.get("word_count", 0),
                                   now=datetime.fromisoformat(r["measured_at"]) if r.get("measured_at") else None)
            s.set_status(no, meta.get("status", "in_progress"), meta.get("status_reason"))
            restored += 1
    _emit({"restored": restored})
