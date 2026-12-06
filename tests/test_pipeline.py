import io
import json
from pathlib import Path

import pytest

from kindlemanga import kcc, mangal
from kindlemanga.config import Config
from kindlemanga.pipeline import run_get

FAKES = Path(__file__).parent / "fakes"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("KINDLEMANGA_MANGAL", str(FAKES / "mangal"))
    monkeypatch.setenv("KINDLEMANGA_KCC_DIR", str(FAKES))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "calls.log"))
    for k in ("FAKE_EMPTY", "FAKE_FAIL_POS", "FAKE_GARBAGE", "FAKE_FAIL", "FAKE_TRUNCATE_POS", "FAKE_BAD_EXT"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(kcc, "kindlegen_ok", lambda: True)
    monkeypatch.chdir(tmp_path)
    return tmp_path / "calls.log"


def calls(log):
    return [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


def get(spec="1-12", cfg=None, pick=None):
    out = io.StringIO()
    rc = run_get("punpun", spec, cfg or Config(), pick, out)
    return rc, out.getvalue()


def test_mobi_without_kindlegen(monkeypatch, env):
    monkeypatch.setattr(kcc, "kindlegen_ok", lambda: False)
    rc, out = get()
    assert rc == 2
    assert "archive.org" in out and "EPUB" in out
    assert calls(env) == []


def test_no_hits(monkeypatch):
    monkeypatch.setenv("FAKE_EMPTY", "1")
    out = io.StringIO()
    assert run_get("zzzz", "1", Config(), None, out) == 1
    assert 'No manga found for "zzzz" on Mangapill' in out.getvalue()


def test_two_hits_need_pick(monkeypatch):
    monkeypatch.setattr(mangal, "search", lambda q, s: [
        mangal.MangaHit(0, "Punpun A", s), mangal.MangaHit(1, "Punpun B", s)])
    rc, out = get()
    assert rc == 2
    assert "Punpun A" in out and "Punpun B" in out and "--pick" in out


def test_batches_download_then_convert(env):
    rc, out = get("1-12", Config(batch=5, format="EPUB"))
    assert rc == 0
    assert "Done: 12 converted, 0 failed" in out
    seq = []
    for c in calls(env):
        if isinstance(c, list):
            if "-d" in c:
                seq.append(("dl", c[c.index("-c") + 1]))
        else:
            seq.append(("conv", None))
    dls = [s[1] for s in seq if s[0] == "dl"]
    assert dls == ["0,1,2,3,4", "5,6,7,8,9", "10,11"]
    # all 5 conversions of batch 1 sit between download 1 and download 2
    kinds = [s[0] for s in seq]
    assert kinds[:7] == ["dl"] + ["conv"] * 5 + ["dl"]


def test_failures_reported(monkeypatch):
    monkeypatch.setenv("FAKE_FAIL_POS", "1")
    real = kcc.convert

    def flaky(src, outdir, cfg):
        if "Chapter 4" in Path(src).name:
            raise kcc.ConvertError("conversion exploded")
        return real(src, outdir, cfg)

    monkeypatch.setattr(kcc, "convert", flaky)
    rc, out = get("1-5", Config(format="EPUB"))
    assert rc == 1
    assert "✗ Chapter 2: boom" in out
    assert "✗ Chapter 4: conversion exploded" in out
    assert "Done: 3 converted, 2 failed" in out


def hits2(monkeypatch):
    monkeypatch.setattr(mangal, "search", lambda q, s: [
        mangal.MangaHit(0, "Punpun A", s), mangal.MangaHit(1, "Punpun B", s)])


@pytest.mark.parametrize("bad", [2, -1])
def test_pick_out_of_range(monkeypatch, env, bad):
    hits2(monkeypatch)
    rc, out = get(pick=bad)
    assert rc == 2
    assert f"--pick {bad} is out of range: found 2 result(s)" in out
    assert "Punpun A" in out and "Punpun B" in out
    assert calls(env) == []


def test_pick_in_range_uses_hit(monkeypatch, env):
    hits2(monkeypatch)
    rc, _ = get("1", Config(format="EPUB"), pick=1)
    assert rc == 0
    assert any("-m" in c and c[c.index("-m") + 1] == "1" for c in calls(env) if isinstance(c, list))


def test_pick_with_no_hits(monkeypatch):
    monkeypatch.setenv("FAKE_EMPTY", "1")
    rc, out = get(pick=0)
    assert rc == 1 and 'No manga found for "punpun" on Mangapill' in out


def test_truncated_download_reported_and_deleted(monkeypatch):
    monkeypatch.setenv("FAKE_TRUNCATE_POS", "1")
    rc, out = get("1-3", Config(format="EPUB"))
    assert rc == 1
    assert "✗ Chapter 2: download was incomplete; run the command again to re-download it" in out
    assert "Done: 2 converted, 1 failed" in out
    assert not list(Path.cwd().rglob("*Chapter 2.cbz"))


def test_progress_line_before_each_batch():
    rc, out = get("1-12", Config(batch=5, format="EPUB"))
    lines = out.splitlines()
    assert "Downloading chapters 1\u20135 (5)\u2026" in lines
    assert "Downloading chapters 6\u201310 (5)\u2026" in lines
    assert "Downloading chapters 11\u201312 (2)\u2026" in lines
    assert lines.index("Downloading chapters 6\u201310 (5)\u2026") > lines.index("\u2713 Chapter 5")
