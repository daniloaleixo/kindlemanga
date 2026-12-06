"""The `get` pipeline: search, select, then download and convert in batches."""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import TextIO

from kindlemanga import chapters, kcc, mangal
from kindlemanga.config import Config

KINDLEGEN_HELP = (
    "kindlegen is required for MOBI output but was not found.\n"
    "Download kindlegen_linux_2.6_i386_v2_9.tar.gz from\n"
    "https://archive.org/download/kindlegen2.9/kindlegen_linux_2.6_i386_v2_9.tar.gz,\n"
    "extract the `kindlegen` binary from it to ~/.config/kindlemanga/kindlegen/kindlegen\n"
    "and run `chmod +x` on it, or set format = \"EPUB\" in your config."
)


def choose_hit(
    query: str, cfg: Config, pick: int | None, out: TextIO
) -> mangal.MangaHit | int:
    """Search and settle on one hit, or print why not and return an exit code."""
    hits = mangal.search(query, cfg.source)
    if not hits:
        print(f'No manga found for "{query}" on {cfg.source}', file=out)
        return 1
    if pick is not None:
        if 0 <= pick < len(hits):
            return hits[pick]
        print(f"--pick {pick} is out of range: found {len(hits)} result(s)", file=out)
        print_hits(hits, out)
        return 2
    if len(hits) > 1:
        print(f'Several matches for "{query}"; choose one with --pick N:', file=out)
        print_hits(hits, out)
        return 2
    return hits[0]


def print_hits(hits: list[mangal.MangaHit], out: TextIO) -> None:
    for h in hits:
        print(f"{h.pick}  {h.name}  ({h.source})", file=out)


def _label(c: chapters.ChapterInfo) -> str:
    if c.number is None:
        return c.name
    return f"{c.number:g}"


def _progress_range(batch: list[chapters.ChapterInfo]) -> str:
    return f"{_label(batch[0])}\u2013{_label(batch[-1])}"


def run_get(query: str, spec: str, cfg: Config, pick: int | None, out: TextIO) -> int:
    if cfg.format == "MOBI" and not kcc.kindlegen_ok():
        print(KINDLEGEN_HELP, file=out)
        return 2

    try:
        picked = choose_hit(query, cfg, pick, out)
        if isinstance(picked, int):
            return picked
        pick = picked.pick
        manga = mangal.resolve(query, cfg.source, pick)
        selection = chapters.select(manga.chapters, spec)
    except (mangal.MangalError, chapters.SpecError) as e:
        print(f"Error: {e}", file=out)
        return 1

    for w in selection.warnings:
        print(f"Warning: {w}", file=out)
    if not selection.chapters:
        print("No chapters selected", file=out)
        return 1

    converted = 0
    failed: list[str] = []

    def fail(name: str, err: str) -> None:
        failed.append(name)
        print(f"✗ {name}: {err}", file=out)

    todo = selection.chapters
    for i in range(0, len(todo), cfg.batch):
        batch = todo[i : i + cfg.batch]
        print(f"Downloading chapters {_progress_range(batch)} ({len(batch)})\u2026", file=out)
        try:
            result = mangal.download(
                query, cfg.source, pick, [c.position for c in batch], Path.cwd()
            )
        except mangal.MangalError as e:
            for c in batch:
                fail(c.name, str(e))
            continue
        failed_pos = {pos: err for pos, _, err in result.failed}
        for c in batch:
            if c.position in failed_pos:
                fail(c.name, failed_pos[c.position])
        ok = [c for c in batch if c.position not in failed_pos]
        for c, path in zip(ok, result.paths):
            if not zipfile.is_zipfile(path):
                path.unlink(missing_ok=True)
                fail(c.name, "download was incomplete; run the command again to re-download it")
                continue
            try:
                kcc.convert(path, kcc.output_dir(path.parent, cfg.format), cfg)
            except kcc.ConvertError as e:
                fail(c.name, str(e))
            else:
                converted += 1
                print(f"✓ {c.name}", file=out)
        for c in ok[len(result.paths):]:
            fail(c.name, "no file was downloaded")

    print(f"Done: {converted} converted, {len(failed)} failed", file=out)
    for name in failed:
        print(f"  failed: {name}", file=out)
    return 1 if failed else 0
