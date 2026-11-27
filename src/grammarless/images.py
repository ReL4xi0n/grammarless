"""Download article images into <article>/images/ as img01.ext, img02.ext, ..."""

from __future__ import annotations

import io
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit

import httpx

_EXT_BY_TYPE = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/webp": ".webp",
                "image/gif": ".gif", "image/svg+xml": ".svg", "image/avif": ".avif"}
_KNOWN_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".avif"}
# Word (python-docx) cannot embed these; convert so the .docx keeps the picture.
_CONVERT_TO_PNG = {".webp", ".avif"}


def _to_png(data: bytes) -> bytes:
    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()


def _extension(url: str, content_type: str) -> str:
    suffix = PurePosixPath(urlsplit(url).path).suffix.lower()
    if suffix in _KNOWN_EXT:
        return ".jpg" if suffix == ".jpeg" else suffix
    return _EXT_BY_TYPE.get(content_type, ".img")


def download_images(urls: list[str], page_url: str, dest: Path,
                    client: httpx.Client | None = None) -> list[dict]:
    absolute = list(dict.fromkeys(urljoin(page_url, u.strip()) for u in urls if u.strip()))
    own = client is None
    client = client or httpx.Client(timeout=20.0, follow_redirects=True,
                                    headers={"User-Agent": "Mozilla/5.0 (grammarless image fetch)"})
    results: list[dict] = []
    n = 0
    try:
        for url in absolute:
            try:
                resp = client.get(url)
                ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
                if resp.status_code != 200:
                    raise ValueError(f"HTTP {resp.status_code}")
                if not ctype.startswith("image/"):
                    raise ValueError(f"not an image ({ctype or 'no content-type'})")
                ext = _extension(url, ctype)
                data = resp.content
                if ext in _CONVERT_TO_PNG:
                    data, ext = _to_png(data), ".png"
                n += 1
                name = f"img{n:02d}{ext}"
                dest.mkdir(parents=True, exist_ok=True)
                (dest / name).write_bytes(data)
                results.append({"url": url, "file": f"images/{name}", "ok": True, "error": None})
            except (httpx.HTTPError, ValueError, OSError) as e:
                results.append({"url": url, "file": None, "ok": False, "error": str(e)})
    finally:
        if own:
            client.close()
    return results
