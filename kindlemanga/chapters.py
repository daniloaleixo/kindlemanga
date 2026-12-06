"""Chapter-number selection over mangal's chapter list."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal


class SpecError(ValueError):
    pass


@dataclass(frozen=True)
class ChapterInfo:
    position: int
    name: str
    number: float | None


@dataclass(frozen=True)
class Selection:
    chapters: list[ChapterInfo]
    warnings: list[str]


_NUM = r"\d+(?:\.\d+)?"
_PART = re.compile(rf"^({_NUM})(?:(-)({_NUM})?)?$")


def parse_spec(spec: str) -> list[tuple[float, float]] | Literal["all"]:
    s = spec.strip().lower()
    if not s:
        raise SpecError("empty chapter spec")
    if s == "all":
        return "all"
    ranges: list[tuple[float, float]] = []
    for part in s.split(","):
        m = _PART.match(part.strip())
        if not m:
            raise SpecError(f"invalid chapter spec part: {part!r}")
        lo = float(m.group(1))
        if m.group(2) is None:
            hi = lo
        elif m.group(3) is None:
            hi = math.inf
        else:
            hi = float(m.group(3))
        if hi < lo:
            raise SpecError(f"range {part!r} ends before it starts")
        ranges.append((lo, hi))
    return ranges


def _fmt(n: float) -> str:
    return str(int(n)) if float(n).is_integer() else str(n)


def _runs(nums: list[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for n in nums:
        if runs and runs[-1][1] == n - 1:
            runs[-1] = (runs[-1][0], n)
        else:
            runs.append((n, n))
    return runs


def select(chapters: list[ChapterInfo], spec: str) -> Selection:
    parsed = parse_spec(spec)
    if parsed == "all":
        return Selection(list(chapters), [])

    present = {c.number for c in chapters if c.number is not None}
    picked: list[ChapterInfo] = []
    warnings: list[str] = []
    seen: set[float] = set()
    dup_warned: set[float] = set()
    for c in chapters:
        if c.number is None or not any(lo <= c.number <= hi for lo, hi in parsed):
            continue
        if c.number in seen:
            if c.number not in dup_warned:
                dup_warned.add(c.number)
                warnings.append(
                    f"Chapter {_fmt(c.number)} is listed twice; using the first"
                )
            continue
        seen.add(c.number)
        picked.append(c)

    for lo, hi in parsed:
        if math.isinf(hi):
            continue
        missing = [
            n for n in range(math.ceil(lo), math.floor(hi) + 1) if float(n) not in present
        ]
        for a, b in _runs(missing):
            warnings.append(
                f"Chapter {a} not found" if a == b else f"Chapters {a}–{b} not found"
            )
    return Selection(picked, warnings)
