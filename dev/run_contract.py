#!/usr/bin/env python3
"""Run the full dev contract suite (repo dev/contract overlay) against the skill.

  python3 dev/run_contract.py [--light] [extra news_sim_check args...]

Copies skills/news-brief + dev/contract into a temp workdir, runs the full suite with
an isolated NEWS_DIGEST_HOME, and forwards the exit code. Never touches real data.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "news-brief"
CONTRACT = REPO / "dev" / "contract"


def main() -> int:
    work = REPO / "dev" / "_work"
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="contract_", dir=work) as td:
        wd = Path(td) / "skill"
        shutil.copytree(SKILL, wd, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for f in CONTRACT.glob("*.py"):
            shutil.copy2(f, wd / "scripts" / f.name)
        home = Path(td) / "home"
        home.mkdir()
        env = dict(os.environ, NEWS_DIGEST_HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "scripts/news_sim_check.py"] + sys.argv[1:],
                           cwd=wd, env=env)
        return r.returncode


if __name__ == "__main__":
    sys.exit(main())
