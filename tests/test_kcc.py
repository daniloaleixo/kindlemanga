import json
import os
from pathlib import Path

import pytest

from kindlemanga import kcc
from kindlemanga.config import Config

FAKES = Path(__file__).parent / "fakes"


@pytest.fixture
def env(monkeypatch, tmp_path):
    kccdir = tmp_path / "kcc"
    kccdir.mkdir()
    (kccdir / "kcc-c2e.py").write_text((FAKES / "kcc-c2e.py").read_text())
    log = tmp_path / "kcc.log"
    monkeypatch.setenv("KINDLEMANGA_KCC_DIR", str(kccdir))
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.delenv("FAKE_FAIL", raising=False)
    src = tmp_path / "Chapter 1.cbz"
    src.write_bytes(b"PK")
    return kccdir, log, src, tmp_path / "out"


def calls(log):
    return [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


def test_existing_output_skips_kcc(env):
    _, log, src, out = env
    out.mkdir()
    (out / "Chapter 1.mobi").write_bytes(b"x")
    assert kcc.convert(src, out, Config()) == out / "Chapter 1.mobi"
    assert calls(log) == []


def test_success_moves_file_and_cleans_tmp(env, monkeypatch, tmp_path):
    kccdir, log, src, out = env
    tmpdirs = []
    import tempfile
    orig = tempfile.TemporaryDirectory

    class Spy(orig):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            tmpdirs.append(Path(self.name))

    monkeypatch.setattr(tempfile, "TemporaryDirectory", Spy)
    res = kcc.convert(src, out, Config())
    assert res == out / "Chapter 1.mobi" and res.read_bytes() == b"done"
    assert tmpdirs and not tmpdirs[0].exists()
    c = calls(log)[0]
    assert Path(c["cwd"]).resolve() == kccdir.resolve()
    assert c["argv"][:3] == ["-p", "K810", "-m"]
    assert "-q" in c["argv"] and c["argv"][c["argv"].index("-f") + 1] == "MOBI"


def test_failure_leaves_nothing(env, monkeypatch):
    _, _, src, out = env
    monkeypatch.setenv("FAKE_FAIL", "1")
    with pytest.raises(kcc.ConvertError, match="conversion exploded"):
        kcc.convert(src, out, Config())
    assert not out.exists() or list(out.iterdir()) == []


def test_no_manga_flag(env):
    _, log, src, out = env
    kcc.convert(src, out, Config(manga=False))
    assert "-m" not in calls(log)[0]["argv"]


def test_output_dir():
    assert kcc.output_dir(Path("/m/X"), "EPUB").name == "epub"
    assert kcc.output_dir(Path("/m/X"), "MOBI").name == "kindle"
    assert kcc.output_dir(Path("/m/X"), "KFX").name == "kindle"


def test_wrong_extension_raises_and_leaves_nothing(env, monkeypatch):
    _, _, src, out = env
    monkeypatch.setenv("FAKE_BAD_EXT", "1")
    with pytest.raises(kcc.ConvertError, match=r"instead of a \.mobi.*kindlegen"):
        kcc.convert(src, out, Config())
    assert not out.exists() or list(out.iterdir()) == []


def test_move_goes_through_part_file(env, monkeypatch):
    _, _, src, out = env
    seen = []
    real = os.replace

    def spy(a, b):
        seen.append((Path(a), Path(b)))
        return real(a, b)

    monkeypatch.setattr(os, "replace", spy)
    res = kcc.convert(src, out, Config())
    assert seen == [(out / ".Chapter 1.mobi.part", res)]
    assert sorted(p.name for p in out.iterdir()) == ["Chapter 1.mobi"]


def test_interrupted_copy_never_uses_final_name(env, monkeypatch):
    _, _, src, out = env

    def boom(a, b, *args, **kw):
        Path(b).write_bytes(b"half")
        raise KeyboardInterrupt

    monkeypatch.setattr(kcc.shutil, "copyfile", boom)
    with pytest.raises(KeyboardInterrupt):
        kcc.convert(src, out, Config())
    assert not (out / "Chapter 1.mobi").exists()
