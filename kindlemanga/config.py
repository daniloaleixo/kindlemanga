"""Configuration loading for kindlemanga."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

FORMATS = ("MOBI", "EPUB", "CBZ", "KFX", "PDF")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    source: str = "Mangapill"
    device: str = "K810"
    format: str = "MOBI"
    manga: bool = True
    batch: int = 10


def load_config(path: Path) -> Config:
    path = Path(path)
    if not path.exists():
        return Config()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: invalid TOML: {e}") from e

    known = {f.name: f.type for f in fields(Config)}
    for key in data:
        if key not in known:
            raise ConfigError(f"unknown config key '{key}' in {path}")

    if "format" in data:
        fmt = str(data["format"]).upper()
        if fmt not in FORMATS:
            raise ConfigError(
                f"invalid value for 'format': {data['format']!r} "
                f"(expected one of {', '.join(FORMATS)})"
            )
        data["format"] = fmt

    expected = {"source": str, "device": str, "manga": bool, "batch": int}
    for key, typ in expected.items():
        if key in data:
            v = data[key]
            if not isinstance(v, typ) or (typ is int and isinstance(v, bool)):
                raise ConfigError(f"invalid value for '{key}': expected {typ.__name__}")
    if data.get("batch", 1) < 1:
        raise ConfigError("invalid value for 'batch': must be at least 1")
    return Config(**data)
