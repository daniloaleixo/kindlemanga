import pytest

from kindlemanga.config import Config, ConfigError, load_config


def test_missing_file_gives_defaults(tmp_path):
    assert load_config(tmp_path / "nope.toml") == Config()


def test_bad_format_lists_choices(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('format = "azw3"\n')
    with pytest.raises(ConfigError, match=r"MOBI, EPUB, CBZ, KFX, PDF"):
        load_config(p)


def test_format_is_normalised(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('format = "mobi"\n')
    assert load_config(p).format == "MOBI"


def test_unknown_key_is_named(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text("colour = 1\n")
    with pytest.raises(ConfigError, match="colour"):
        load_config(p)
