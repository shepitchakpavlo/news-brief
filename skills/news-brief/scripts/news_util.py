"""news_util.py — small shared helpers: PyYAML message, stdio, read-only SQLite URI."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


def yaml_missing_msg() -> str:
    """PyYAML is required to read config.yaml — missing module is fatal (exit 2)."""
    return (f"PyYAML (модуль `yaml`) не встановлено для інтерпретатора {sys.executable} — "
            f"встанови: {sys.executable} -m pip install pyyaml (або запускай скіл "
            f"інтерпретатором, у якого є `yaml`; references/setup.md §1)")


def safe_stdio() -> None:
    """Never crash printing Ukrainian/Cyrillic messages under an ASCII locale."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):  # pragma: no cover
            pass


def sqlite_ro(path) -> sqlite3.Connection:
    """Read-only SQLite connection whose URI survives `#`, `%`, `?`, spaces and non-ASCII."""
    p = Path(str(path)).expanduser().resolve()
    return sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)
