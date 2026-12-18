"""reader_env.py — environment reads for the skill scripts, in one place."""
from __future__ import annotations

import os


def env_home():
    """$NEWS_DIGEST_HOME or None; callers apply their own default."""
    return os.environ.get("NEWS_DIGEST_HOME")


def env_input():
    """$NEWS_DIGEST_INPUT or None."""
    return os.environ.get("NEWS_DIGEST_INPUT")
