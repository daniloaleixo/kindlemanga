import pytest

from pathlib import Path

from kindlemanga import cli, kcc, mangal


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


FAKES = Path(__file__).parent / "fakes"


@pytest.fixture
def fakes(monkeypatch, tmp_path):
    monkeypatch.setenv("KINDLEMANGA_MANGAL", str(FAKES / "mangal"))
    monkeypatch.setenv("KINDLEMANGA_KCC_DIR", str(FAKES))
    monkeypatch.setenv("KINDLEMANGA_CONFIG", str(tmp_path / "none.toml"))
    for k in ("FAKE_EMPTY", "FAKE_LOG", "FAKE_FAIL_POS", "FAKE_GARBAGE"):
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def two_hits(q, s):
    return [mangal.MangaHit(0, "Punpun A", s), mangal.MangaHit(1, "Punpun B", s)]


def test_search_prints_hits(fakes, capsys):
    assert cli.main(["search", "punpun"]) == 0
    assert "0  Oyasumi Punpun  (Mangapill)" in capsys.readouterr().out


def test_search_no_results(fakes, capsys):
    fakes.setenv("FAKE_EMPTY", "1")
    assert cli.main(["search", "zzzz"]) == 1
    assert 'No manga found for "zzzz" on Mangapill' in capsys.readouterr().out


def test_chapters_lists(fakes, capsys):
    assert cli.main(["chapters", "punpun"]) == 0
    assert "12  Chapter 12" in capsys.readouterr().out


def test_chapters_no_results(fakes, capsys):
    fakes.setenv("FAKE_EMPTY", "1")
    assert cli.main(["chapters", "zzzz"]) == 1
    assert 'No manga found for "zzzz" on Mangapill' in capsys.readouterr().out


def test_chapters_ambiguous(fakes, capsys):
    fakes.setattr(mangal, "search", two_hits)
    assert cli.main(["chapters", "punpun"]) == 2
    out = capsys.readouterr().out
    assert "Punpun A" in out and "Punpun B" in out and "--pick" in out


def test_doctor(fakes, tmp_path, capsys):
    fakes.setattr(kcc, "kindlegen_ok", lambda: False)
    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "mangal runs: ok" in out and "kindlegen: missing" in out
    (tmp_path / "c.toml").write_text('format = "EPUB"\n')
    fakes.setenv("KINDLEMANGA_CONFIG", str(tmp_path / "c.toml"))
    assert cli.main(["doctor"]) == 0
    assert "kindlegen: missing" in capsys.readouterr().out
