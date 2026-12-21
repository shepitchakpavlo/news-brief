"""reader_bin.py — resolve the configured reader binary to a validated executable path."""
from __future__ import annotations

import os
import shutil
from pathlib import Path


def resolve_reader_bin(value: str):
    """Resolve `sources.bw_bin` (or `blogwatcher-cli`) to an absolute executable path.

    argv-list only (no shell=True); returns None when missing or not an executable file.
    """
    raw = (value or "").strip()
    try:
        if raw:
            if os.sep not in raw and (os.altsep is None or os.altsep not in raw):
                cand = Path(shutil.which(raw) or "")
            else:
                cand = Path(raw).expanduser()
        else:
            cand = Path(shutil.which("blogwatcher-cli") or "")
        if not str(cand) or not cand.is_file() or not os.access(cand, os.X_OK):
            return None
        return cand.resolve()
    except (OSError, ValueError):
        return None
