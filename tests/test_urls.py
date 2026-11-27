import pytest

from grammarless.urls import slugify, to_beta_url


def test_beta_url_swaps_host_only():
    assert to_beta_url("https://old.example/a-b/?x=1", "old.example", "new.example") == "https://new.example/a-b/?x=1"


def test_beta_url_rejects_other_hosts():
    with pytest.raises(ValueError):
        to_beta_url("https://other.example/a/", "old.example", "new.example")


def test_slug_is_windows_safe():
    s = slugify(1, "New Cancer Drug: 100% Success Breakthrough")
    assert s == "0001-new-cancer-drug-100-success-breakthrough"
    assert slugify(2, "İçerik / Test?") == "0002-icerik-test"
    long = slugify(3, "x" * 200)
    assert len(long) <= 60 and not long.endswith("-")


def test_slug_of_symbol_only_title_still_has_prefix():
    assert slugify(4, "???") == "0004"
