import base64

import docx
import pytest
from conftest import build_article

from grammarless.article import parse_article
from grammarless.package import build_docx

# 1x1 transparent PNG
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def with_image(md: str) -> str:
    return md.replace("## Choosing a Bin", "## Choosing a Bin\n\n![a compost bin](images/img01.png)")


@pytest.fixture
def article_dir(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "img01.png").write_bytes(PNG)
    return tmp_path


def paragraphs(path):
    return docx.Document(path).paragraphs


def test_heading_styles_and_picture(article_dir):
    build_docx(parse_article(with_image(build_article())), article_dir, article_dir / "a.docx")
    d = docx.Document(article_dir / "a.docx")
    styles = [p.style.name for p in d.paragraphs if p.style.name.startswith("Heading")]
    assert styles.count("Heading 1") == 1 and "Heading 2" in styles and "Heading 3" in styles
    assert len(d.inline_shapes) == 1


def test_table_becomes_word_table(article_dir):
    build_docx(parse_article(build_article()), article_dir, article_dir / "a.docx")
    t = docx.Document(article_dir / "a.docx").tables
    assert len(t) == 1 and len(t[0].rows) == 4 and t[0].cell(1, 0).text == "Grass"


def test_references_are_numbered_list_without_literal_numbers(article_dir):
    build_docx(parse_article(build_article()), article_dir, article_dir / "a.docx")
    refs = [p for p in paragraphs(article_dir / "a.docx") if p.style.name == "List Number"]
    assert len(refs) == 2 and refs[0].text.startswith("Example Org.")


def test_front_matter_not_in_docx(article_dir):
    build_docx(parse_article(build_article()), article_dir, article_dir / "a.docx")
    text = "\n".join(p.text for p in paragraphs(article_dir / "a.docx"))
    assert "meta_title" not in text and "---" not in text


def test_missing_image_file_is_skipped_with_placeholder(tmp_path):
    build_docx(parse_article(with_image(build_article())), tmp_path, tmp_path / "a.docx")
    assert any("[image missing" in p.text for p in paragraphs(tmp_path / "a.docx"))


def test_unsupported_image_becomes_placeholder_not_crash(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "img01.png").write_bytes(b"not really an image")
    build_docx(parse_article(with_image(build_article())), tmp_path, tmp_path / "a.docx")
    assert any("[image unsupported" in p.text for p in paragraphs(tmp_path / "a.docx"))


def test_inline_markdown_is_cleaned_in_docx(article_dir):
    md = build_article().replace("Kitchen scraps", "**Kitchen** [scraps](https://x.example/s)", 1)
    build_docx(parse_article(md), article_dir, article_dir / "a.docx")
    text = "\n".join(p.text for p in paragraphs(article_dir / "a.docx"))
    assert "Kitchen scraps" in text and "](" not in text and "**" not in text
