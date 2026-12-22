"""reader_env.py — every environment read of the skill scripts, in ONE place.

Only the variables declared in `metadata.hermes.permissions.env` are read:
NEWS_DIGEST_HOME, PATH, HOME, PYTHONPATH, PYTHONDONTWRITEBYTECODE, TMPDIR, TEMP, TMP.
No helper enumerates or copies the whole process environment.
"""
from __future__ import annotations

import os

ALLOWED_ENV = ("NEWS_DIGEST_HOME", "PATH", "HOME", "PYTHONPATH",
               "PYTHONDONTWRITEBYTECODE", "TMPDIR", "TEMP", "TMP")


def env_home():
    """$NEWS_DIGEST_HOME or None; callers apply their own default."""
    return os.environ.get("NEWS_DIGEST_HOME")


def env_path():
    """$PATH used for the reader binary lookup; empty string when unset."""
    return os.environ.get("PATH") or ""


def env_map() -> dict:
    """Child-process environment built only from the declared allowlist."""
    out = {}
    for name in ALLOWED_ENV:
        val = os.environ.get(name)
        if val is not None:
            out[name] = val
    return out
