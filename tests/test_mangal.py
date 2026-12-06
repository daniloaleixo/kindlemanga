import json
from pathlib import Path

import pytest

from kindlemanga import mangal

FAKE = Path(__file__).parent / "fakes" / "mangal"


@pytest.fixture(autouse=True)
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("KINDLEMANGA_MANGAL", str(FAKE))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "argv.log"))
    for k in ("FAKE_EMPTY", "FAKE_FAIL_POS", "FAKE_GARBAGE"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "argv.log"


def last_argv(log):
    return json.loads(log.read_text().splitlines()[-1])


def test_search_hits(fake):
    hits = mangal.search("punpun", "Mangapill")
    assert hits == [mangal.MangaHit(0, "Oyasumi Punpun", "Mangapill")]


def test_search_empty(monkeypatch):
    monkeypatch.setenv("FAKE_EMPTY", "1")
    assert mangal.search("zzz", "Mangapill") == []


def test_resolve_returns_chapters_with_numbers(fake):
    m = mangal.resolve("punpun", "Mangapill", 0)
    assert m.name == "Oyasumi Punpun"
    assert len(m.chapters) == 12
    assert m.chapters[0].position == 0 and m.chapters[0].number == 1
    assert m.chapters[11].name == "Chapter 12"
    assert last_argv(fake) == ["inline", "-S", "Mangapill", "-q", "punpun", "-m", "0", "-c", "all", "-j"]


def test_download_all_ok(fake, tmp_path):
    r = mangal.download("punpun", "Mangapill", 0, [0, 1, 2], tmp_path / "dl")
    assert len(r.paths) == 3 and r.failed == []
    assert all(p.exists() for p in r.paths)
    assert "-c" in last_argv(fake) and "0,1,2" in last_argv(fake)


def test_download_partial_success(monkeypatch, fake, tmp_path):
    monkeypatch.setenv("FAKE_FAIL_POS", "1")
    r = mangal.download("punpun", "Mangapill", 0, [0, 1, 2], tmp_path / "dl")
    assert len(r.paths) == 2
    assert r.failed == [(1, "Chapter 2", "boom")]
    argv = last_argv(fake)
    assert argv[argv.index("-c") + 1] == "0,1,2"


def test_download_unstructured_failure_raises(monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_GARBAGE", "1")
    with pytest.raises(mangal.MangalError, match="kaboom"):
        mangal.download("punpun", "Mangapill", 0, [0], tmp_path / "dl")


def test_missing_binary(monkeypatch):
    monkeypatch.setenv("KINDLEMANGA_MANGAL", "/nonexistent/mangal")
    with pytest.raises(mangal.MangalError):
        mangal.search("x", "Mangapill")
