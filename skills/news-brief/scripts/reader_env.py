"""reader_env.py — every environment read of the skill scripts, in ONE place."""
from __future__ import annotations

import os


def env_home():
    """$NEWS_DIGEST_HOME or None; callers apply their own default."""
    return os.environ.get("NEWS_DIGEST_HOME")


def env_input():
    """$NEWS_DIGEST_INPUT or None."""
    return os.environ.get("NEWS_DIGEST_INPUT")


def env_get(name: str, default=None):
    """Any one declared variable (kept here so no other module touches os.environ)."""
    return os.environ.get(name, default)


def env_map() -> dict:
    """A copy of the process environment for child processes."""
    return dict(os.environ)
