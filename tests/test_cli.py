import pytest

from kindlemanga import cli


@pytest.fixture
def captured(monkeypatch, tmp_path):
    monkeypatch.setenv("KINDLEMANGA_CONFIG", str(tmp_path / "none.toml"))
    got = {}

    def fake(query, spec, cfg, pick, out):
        got.update(query=query, spec=spec, cfg=cfg, pick=pick)
        return 0

    monkeypatch.setattr(cli, "run_get", fake)
    return got


def test_format_flag_overrides_config(monkeypatch, tmp_path, captured):
    (tmp_path / "c.toml").write_text('format = "CBZ"\ndevice = "KS"\n')
    monkeypatch.setenv("KINDLEMANGA_CONFIG", str(tmp_path / "c.toml"))
    assert cli.main(["get", "punpun", "1-3", "--format", "epub", "--pick", "1"]) == 0
    assert captured["cfg"].format == "EPUB"
    assert captured["cfg"].device == "KS"
    assert captured["pick"] == 1


def test_no_manga(captured):
    cli.main(["get", "punpun", "all", "--no-manga"])
    assert captured["cfg"].manga is False


def test_unknown_subcommand():
    with pytest.raises(SystemExit) as e:
        cli.main(["frobnicate"])
    assert e.value.code == 2
