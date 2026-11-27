import pytest
from conftest import META_DESC, META_TITLE, build_article

from grammarless.article import measured_paragraphs, measured_text, parse_article
from grammarless.validate import validate

KW = ["compost bin", "green waste"]


def codes(md, cfg, kws=KW):
    return {i.code for i in validate(parse_article(md), kws, cfg)}


def test_fixture_meta_lengths_exact():
    assert len(META_TITLE) == 60 and len(META_DESC) == 160


def test_good_fixture_has_no_issues(good, cfg):
    assert validate(parse_article(good), KW, cfg) == []


@pytest.mark.parametrize("mutate,code", [
    (lambda s: s.replace("## Frequently", "# Extra\n\n## Frequently"), "h1_count"),
    (lambda s: s.replace("## Choosing a Bin", "## How to Choose a Bin"), "wh_heading"),
    (lambda s: s.replace("### Is compost", "### What compost"), "faq_not_yes_no"),
    (lambda s: s.replace("### Will compost attract pests?", "### Will compost attract pests"), "faq_not_yes_no"),
    (lambda s: s + "\nSee [1].\n", "bracket_marker"),
    (lambda s: s.replace("meta_title: ", "meta_title: X"), "meta_title_length"),
    (lambda s: s.replace("meta_description: ", "meta_description: X"), "meta_description_length"),
    (lambda s: s.replace("1. ", "1. mayoclinic.org ", 1), "competitor_source"),
    (lambda s: s.replace("center", "centre", 1), "uk_spelling"),
    (lambda s: s.replace("Kitchen scraps", "Of course kitchen scraps", 1), "banned_phrase"),
    (lambda s: s.replace("## References", "H2 Extra line\n\n## References"), "heading_label_text"),
    (lambda s: s.replace("https://example.org/composting", "no link here"), "reference_no_link"),
    (lambda s: s.replace("## Using Finished Compost", "On this page you can read more.\n\n## Using Finished Compost"), "on_this_page"),
    (lambda s: s.replace("### Can a compost bin smell bad?\n\n", "### Can a compost bin smell bad?\n\nYes. "), "faq_yes_no_opener"),
])
def test_single_violation_detected(good, cfg, mutate, code):
    assert code in codes(mutate(good), cfg)


def test_missing_keyword_reported(good, cfg):
    assert "keyword_missing" in codes(good, cfg, KW + ["solar panel"])


def test_keyword_match_ignores_typography(good, cfg):
    md = good.replace("gardener's", "Gardener’s")
    assert "keyword_missing" not in codes(md, cfg, ["gardener's"])


def test_keyword_match_collapses_whitespace_and_case(good, cfg):
    assert "keyword_missing" not in codes(good, cfg, ["Compost  Bin"])


def test_keyword_in_notes_accepted(cfg):
    md = build_article(notes='keyword_notes:\n  liver problem disease: "split naturally"\n')
    a = parse_article(md)
    assert a.keyword_notes == {"liver problem disease": "split naturally"}
    assert "keyword_missing" not in {i.code for i in validate(a, ["liver problem disease"], cfg)}


def test_too_few_content_sections(good, cfg):
    md = good.replace("## Keeping the Pile Moist", "### Keeping the Pile Moist").replace(
        "## Using Finished Compost", "### Using Finished Compost")
    assert "h2_count" in codes(md, cfg)


def test_two_tables_flagged(good, cfg):
    table = "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n| 5 | 6 |"
    assert "table_count" in codes(good.replace("## Using Finished Compost", table + "\n\n## Using Finished Compost"), cfg)


def test_wide_table_flagged(good, cfg):
    md = good.replace("| Material | Type | Note |", "| Material | Type | Note | A | B |")
    assert "table_shape" in codes(md, cfg)


def test_faq_missing(good, cfg):
    assert "faq_missing" in codes(good.replace("## Frequently Asked Questions", "## Common Points"), cfg)


def test_short_article_flagged(cfg):
    md = build_article().split("## Balancing")[0] + "## References\n\n1. X. https://x.org\n"
    assert "word_count" in codes(md, cfg)


def test_measured_text_excludes_references_and_images(good):
    md = good.replace("## Choosing a Bin", "## Choosing a Bin\n\n![a bin](images/img01.jpg)")
    a = parse_article(md)
    t = measured_text(a)
    assert "https://" not in t and "![" not in t and "doi:" not in t
    assert "Home Composting Basics" in t and "Frequently Asked Questions" in t
    ids = [pid for pid, _ in measured_paragraphs(a)]
    assert ids[0] == "p01" and ids == sorted(ids) and len(ids) == len(set(ids))


def test_measured_text_has_no_table_pipes(good):
    t = measured_text(parse_article(good))
    assert "|" not in t and "Grass Green Wet" in t


@pytest.mark.parametrize("heading", ["Sources", "References and Further Reading", "References:", "**References**"])
def test_reference_heading_variants_recognized(good, cfg, heading):
    md = good.replace("## References", f"## {heading}")
    assert validate(parse_article(md), KW, cfg) == []
    assert "https://" not in measured_text(parse_article(md))


def test_banned_phrase_with_curly_apostrophe_in_config(good, cfg):
    from dataclasses import replace
    c = replace(cfg, banned_phrases=("it\u2019s worth noting",))
    md = good.replace("Kitchen scraps", "It's worth noting that kitchen scraps", 1)
    assert "banned_phrase" in {i.code for i in validate(parse_article(md), KW, c)}


def test_measured_text_strips_inline_markdown(good):
    md = good.replace("Kitchen scraps", "**Kitchen** [scraps](https://x.example/s)", 1)
    t = measured_text(parse_article(md))
    assert "Kitchen scraps" in t and "**" not in t and "x.example" not in t
