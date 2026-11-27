"""URL host mapping and filesystem-safe slugs."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

_MAX_SLUG = 60


def to_beta_url(old_url: str, old_host: str, new_host: str) -> str:
    parts = urlsplit(old_url)
    if parts.hostname != old_host:
        raise ValueError(f"Unexpected host {parts.hostname!r} in {old_url!r}; expected {old_host!r}")
    return urlunsplit(parts._replace(netloc=new_host))


def slugify(no: int, title: str) -> str:
    text = title.replace("İ", "I").replace("ı", "i")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    words = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    slug = f"{no:04d}-{words}" if words else f"{no:04d}"
    return slug[:_MAX_SLUG].rstrip("-")
