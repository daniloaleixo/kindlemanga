"""Wrapper around the KCC fork's kcc-c2e.py."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from kindlemanga.config import Config


class ConvertError(Exception):
    pass


_EXT = {"MOBI": "mobi", "KFX": "epub", "EPUB": "epub", "CBZ": "cbz", "PDF": "pdf"}


def _kcc_dir() -> Path:
    return Path(os.environ.get("KINDLEMANGA_KCC_DIR", "/opt/kcc"))


def output_dir(manga_dir: Path, fmt: str) -> Path:
    fmt = fmt.upper()
    return Path(manga_dir) / ("kindle" if fmt in ("MOBI", "KFX") else fmt.lower())


def kindlegen_ok() -> bool:
    try:
        proc = subprocess.run(["kindlegen"], capture_output=True, text=True)
    except OSError:
        return False
    return "kindlegen" in (proc.stdout + proc.stderr).lower()


def convert(src: Path, outdir: Path, cfg: Config) -> Path | None:
    src, outdir = Path(src), Path(outdir)
    ext = _EXT[cfg.format.upper()]
    existing = outdir / f"{src.stem}.{ext}"
    if existing.exists():
        return existing

    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "kcc-c2e.py", "-p", cfg.device]
    if cfg.manga:
        cmd.append("-m")
    cmd += ["-q", "-f", cfg.format.upper()]
    with tempfile.TemporaryDirectory(prefix="kindlemanga-") as tmp:
        cmd += ["-o", tmp, str(src.resolve())]
        try:
            proc = subprocess.run(
                cmd, cwd=_kcc_dir(), capture_output=True, text=True
            )
        except OSError as e:
            raise ConvertError(f"cannot run KCC: {e}") from e
        if proc.returncode != 0:
            tail = (proc.stdout + proc.stderr).splitlines()[-20:]
            raise ConvertError("\n".join(tail))
        produced = [p for p in Path(tmp).iterdir() if p.is_file()]
        if len(produced) != 1:
            raise ConvertError(
                f"expected one output file from KCC, found {len(produced)}"
            )
        made = produced[0]
        if made.suffix != f".{ext}":
            raise ConvertError(
                f"KCC produced {made.name} instead of a .{ext}"
                + (" — is kindlegen working?" if ext == "mobi" else "")
            )
        dest = outdir / made.name
        part = outdir / f".{made.name}.part"
        try:
            shutil.copyfile(made, part)
            os.replace(part, dest)
        finally:
            part.unlink(missing_ok=True)
        return dest
