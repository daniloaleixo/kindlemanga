"""Command line interface."""
from __future__ import annotations

import argparse
import dataclasses
import os
import subprocess
import sys
from pathlib import Path

from kindlemanga import kcc, mangal
from kindlemanga.config import FORMATS, Config, ConfigError, load_config
from kindlemanga.pipeline import run_get


def _config_path() -> Path:
    env = os.environ.get("KINDLEMANGA_CONFIG")
    return Path(env) if env else Path.home() / ".config/kindlemanga/config.toml"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kindlemanga")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--source")

    g = sub.add_parser("get", help="download and convert chapters")
    g.add_argument("query")
    g.add_argument("spec", help='chapters, e.g. "51-147", "1,3,5-9", "all"')
    common(g)
    g.add_argument("--pick", type=int)
    g.add_argument("--device")
    g.add_argument("--format", choices=[f.lower() for f in FORMATS] + list(FORMATS))
    g.add_argument("--batch", type=int)
    g.add_argument("--no-manga", action="store_true", help="left-to-right reading")

    s = sub.add_parser("search", help="list matching manga")
    s.add_argument("query")
    common(s)

    c = sub.add_parser("chapters", help="list chapters of a manga")
    c.add_argument("query")
    common(c)
    c.add_argument("--pick", type=int)

    sub.add_parser("doctor", help="check the installation")
    return p


def _override(cfg: Config, args: argparse.Namespace) -> Config:
    changes = {}
    for k in ("source", "device", "batch"):
        v = getattr(args, k, None)
        if v is not None:
            changes[k] = v
    if getattr(args, "format", None):
        changes["format"] = args.format.upper()
    if getattr(args, "no_manga", False):
        changes["manga"] = False
    cfg = dataclasses.replace(cfg, **changes)
    if cfg.batch < 1:
        raise ConfigError("invalid value for 'batch': must be at least 1")
    return cfg


def _resolve_pick(query: str, cfg: Config, pick: int | None) -> int | str:
    """Return the pick to use, or an error message."""
    hits = mangal.search(query, cfg.source)
    if not hits:
        return f'No manga found for "{query}" on {cfg.source}'
    if pick is None:
        if len(hits) > 1:
            return "Several matches; choose one with --pick N"
        return hits[0].pick
    return pick


def _doctor(cfg_path: Path) -> int:
    ok_all = True

    def line(label: str, ok: bool, hint: str, required: bool = True) -> None:
        nonlocal ok_all
        print(f"{label}: {'ok' if ok else 'missing'}" + ("" if ok else f"  ({hint})"))
        if required and not ok:
            ok_all = False

    try:
        proc = subprocess.run(
            [mangal._binary(), "version"], capture_output=True, text=True
        )
        mangal_ok = proc.returncode == 0
    except OSError:
        mangal_ok = False
    line("mangal runs", mangal_ok, "install mangal or set KINDLEMANGA_MANGAL")
    line("KCC directory", (kcc._kcc_dir() / "kcc-c2e.py").exists(),
         f"expected kcc-c2e.py in {kcc._kcc_dir()}; set KINDLEMANGA_KCC_DIR")
    try:
        cfg = load_config(cfg_path)
        cfg_ok, cfg_hint = True, ""
    except ConfigError as e:
        cfg, cfg_ok, cfg_hint = Config(), False, str(e)
    line("config loads", cfg_ok, cfg_hint)
    line("kindlegen", kcc.kindlegen_ok(),
         "needed for MOBI; see the README or set format = \"EPUB\"",
         required=cfg.format == "MOBI")
    return 0 if ok_all else 1


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    cfg_path = _config_path()
    if args.command == "doctor":
        return _doctor(cfg_path)
    try:
        cfg = _override(load_config(cfg_path), args)
    except ConfigError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    if args.command == "get":
        return run_get(args.query, args.spec, cfg, args.pick, sys.stdout)

    try:
        if args.command == "search":
            hits = mangal.search(args.query, cfg.source)
            if not hits:
                print(f'No manga found for "{args.query}" on {cfg.source}')
                return 1
            for h in hits:
                print(f"{h.pick}  {h.name}  ({h.source})")
            return 0
        pick = _resolve_pick(args.query, cfg, args.pick)
        if isinstance(pick, str):
            print(pick)
            return 1 if pick.startswith("No manga") else 2
        manga = mangal.resolve(args.query, cfg.source, pick)
        for c in manga.chapters:
            num = "?" if c.number is None else f"{c.number:g}"
            print(f"{num}  {c.name}")
        return 0
    except mangal.MangalError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
