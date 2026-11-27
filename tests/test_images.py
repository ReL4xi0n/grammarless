import httpx

from grammarless.images import download_images

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def client(content_type="image/jpeg", body=PNG, seen=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(req.url))
        return httpx.Response(200, headers={"content-type": content_type}, content=body)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_relative_and_query_urls_resolve_and_keep_extension(tmp_path):
    seen = []
    res = download_images(["/wp-content/a.jpg?ver=2"], "https://new.example/post/", tmp_path,
                          client=client(seen=seen))
    assert seen == ["https://new.example/wp-content/a.jpg?ver=2"]
    assert res[0]["file"] == "images/img01.jpg" and res[0]["ok"] is True
    assert (tmp_path / "img01.jpg").read_bytes() == PNG


def test_duplicate_urls_downloaded_once(tmp_path):
    seen = []
    res = download_images(["https://x/a.png", "https://x/a.png"], "https://x/", tmp_path, client=client(seen=seen))
    assert len(res) == 1 and len(seen) == 1


def test_extension_from_content_type_when_missing(tmp_path):
    res = download_images(["https://x/image"], "https://x/", tmp_path, client=client("image/gif"))
    assert res[0]["file"] == "images/img01.gif"


def test_non_image_response_is_reported_not_saved(tmp_path):
    r = download_images(["https://x/a.jpg"], "https://x/", tmp_path, client=client("text/html", b"<html>"))[0]
    assert r["ok"] is False and r["file"] is None and "text/html" in r["error"]
    assert not any(tmp_path.iterdir())


def test_numbering_counts_only_successes(tmp_path):
    def handler(req):
        if "bad" in str(req.url):
            return httpx.Response(404)
        return httpx.Response(200, headers={"content-type": "image/png"}, content=PNG)
    c = httpx.Client(transport=httpx.MockTransport(handler))
    res = download_images(["https://x/bad.png", "https://x/good.png"], "https://x/", tmp_path, client=c)
    assert [r["file"] for r in res] == [None, "images/img01.png"]


def _webp_bytes() -> bytes:
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buf, format="WEBP")
    return buf.getvalue()


def test_webp_is_converted_to_png(tmp_path):
    res = download_images(["https://x/a.webp"], "https://x/", tmp_path, client=client("image/webp", _webp_bytes()))
    assert res[0]["file"] == "images/img01.png"
    assert (tmp_path / "img01.png").read_bytes().startswith(b"\x89PNG")
