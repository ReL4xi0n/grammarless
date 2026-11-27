from pathlib import Path

import pytest

from grammarless.config import load_config


def test_defaults_when_only_paths_given(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('excel_path = "a.xlsx"\ndb_path = "d.db"\noutput_dir = "out"\n')
    c = load_config(p)
    assert c.max_rounds == 4 and c.target_score == 15.0
    assert c.max_articles_per_day == 10 and c.max_measurements_per_day == 60
    assert c.keywords_per_article == 5 and c.banned_phrases == ()


def test_paths_resolve_relative_to_config_dir(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('excel_path = "a.xlsx"\ndb_path = "data/d.db"\noutput_dir = "out"\n')
    c = load_config(p)
    assert c.db_path == tmp_path / "data" / "d.db"


def test_lists_become_tuples(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('excel_path="a"\ndb_path="d"\noutput_dir="o"\nbanned_phrases=["of course"]\n')
    assert load_config(p).banned_phrases == ("of course",)


def test_missing_file_raises_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="config.toml"):
        load_config(tmp_path / "config.toml")


def test_relative_config_path_gives_absolute_paths(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text('excel_path="a"\ndb_path="d.db"\noutput_dir="o"\n')
    monkeypatch.chdir(tmp_path)
    c = load_config(Path("config.toml"))
    assert c.output_dir.is_absolute() and c.output_dir == tmp_path / "o"
