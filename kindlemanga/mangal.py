"""Wrapper around `mangal inline`."""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from kindlemanga.chapters import ChapterInfo


class MangalError(Exception):
    pass


@dataclass
class MangaHit:
    pick: int
    name: str
    source: str


@dataclass
class Manga:
    name: str
    chapters: list[ChapterInfo]


@dataclass
class DownloadResult:
    paths: list[Path]
    failed: list[tuple[int, str, str]]  # position, name, error


def _binary() -> str:
    return os.environ.get("KINDLEMANGA_MANGAL", "mangal")


def _run(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    full_env = {**os.environ, **env} if env else None
    try:
        return subprocess.run(
            [_binary(), "inline", *args],
            capture_output=True, text=True, env=full_env,
        )
    except OSError as e:
        raise MangalError(f"cannot run mangal ({_binary()}): {e}") from e


def _json(args: list[str]) -> dict:
    proc = _run(args)
    if proc.returncode != 0:
        raise MangalError(proc.stderr.strip() or f"mangal exited {proc.returncode}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise MangalError(f"mangal returned invalid JSON: {e}") from e


def search(query: str, source: str) -> list[MangaHit]:
    data = _json(["-S", source, "-q", query, "-j"])
    return [
        MangaHit(pick=i, name=r["mangal"]["name"], source=r.get("source", source))
        for i, r in enumerate(data.get("result") or [])
    ]


def resolve(query: str, source: str, pick: int) -> Manga:
    data = _json(["-S", source, "-q", query, "-m", str(pick), "-c", "all", "-j"])
    results = data.get("result") or []
    if not results:
        raise MangalError(f"no manga found for {query!r} in {source}")
    m = results[0]["mangal"]
    chapters = [
        ChapterInfo(position=i, name=c["name"], number=c.get("number"))
        for i, c in enumerate(m.get("chapters") or [])
    ]
    return Manga(name=m["name"], chapters=chapters)


def download(query: str, source: str, pick: int, positions: list[int], dest: Path) -> DownloadResult:
    env = {
        "MANGAL_DOWNLOADER_PATH": str(dest),
        "MANGAL_FORMATS_USE": "cbz",
        "MANGAL_DOWNLOADER_CREATE_MANGA_DIR": "true",
    }
    proc = _run(
        ["-S", source, "-q", query, "-m", str(pick),
         "-c", ",".join(str(p) for p in positions), "-d"],
        env,
    )
    failed: list[tuple[int, str, str]] = []
    for line in proc.stderr.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(ev, dict) and ev.get("event") == "chapter_error":
            failed.append((int(ev["position"]), ev["name"], ev["error"]))
    if proc.returncode != 0 and not failed:
        raise MangalError(proc.stderr.strip() or f"mangal exited {proc.returncode}")
    paths = [Path(l) for l in proc.stdout.splitlines() if l.strip()]
    return DownloadResult(paths=paths, failed=failed)
