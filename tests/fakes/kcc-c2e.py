"""Fake kcc-c2e.py. Controlled by env vars:
FAKE_LOG   file to append argv + cwd (JSON)
FAKE_BAD_EXT  if set, produce .epub whatever the format
FAKE_FAIL  if set, write a partial file then exit 1
"""
import json, os, sys
from pathlib import Path

argv = sys.argv[1:]
if os.environ.get("FAKE_LOG"):
    with open(os.environ["FAKE_LOG"], "a") as f:
        f.write(json.dumps({"argv": argv, "cwd": os.getcwd()}) + "\n")

out = Path(argv[argv.index("-o") + 1])
src = Path(argv[-1])
fmt = argv[argv.index("-f") + 1]
ext = {"MOBI": "mobi", "KFX": "epub"}.get(fmt, fmt.lower())
if os.environ.get("FAKE_BAD_EXT"):
    ext = "epub"
target = out / f"{src.stem}.{ext}"
target.write_bytes(b"partial")
if os.environ.get("FAKE_FAIL"):
    print("line one\nconversion exploded", file=sys.stderr)
    sys.exit(1)
target.write_bytes(b"done")
print("ok")
