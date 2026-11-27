"""Load pipeline settings from a private config.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

_PATH_FIELDS = ("excel_path", "db_path", "output_dir")
_TUPLE_FIELDS = ("banned_phrases", "uk_spellings", "competitor_domains")


@dataclass(frozen=True)
class Config:
    excel_path: Path
    db_path: Path
    output_dir: Path
    max_articles_per_day: int = 10
    max_measurements_per_day: int = 60
    max_rounds: int = 4
    target_score: float = 15.0
    keywords_per_article: int = 5
    banned_phrases: tuple[str, ...] = ()
    uk_spellings: tuple[str, ...] = ()
    competitor_domains: tuple[str, ...] = ()
    old_host: str = ""
    new_host: str = ""


def load_config(path: Path = Path("config.toml")) -> Config:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Config)}
    values = {k: v for k, v in raw.items() if k in known}
    base = path.resolve().parent
    for key in _PATH_FIELDS:
        if key in values:
            values[key] = base / values[key]
    for key in _TUPLE_FIELDS:
        if key in values:
            values[key] = tuple(values[key])
    return Config(**values)
