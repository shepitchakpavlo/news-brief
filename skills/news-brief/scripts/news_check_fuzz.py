"""news_check_fuzz.py — seeded invariant fuzz + differential check (contract)."""
from __future__ import annotations

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import news_check_cfg as C  # noqa: E402
from news_check_cfg import RUNS  # noqa: E402
from news_check_base import sel  # noqa: E402
import news_fuzz_check  # noqa: E402
import news_diff_check  # noqa: E402

_skill_md = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "SKILL.md"), encoding="utf-8").read()
assert "before any ordinary non-quota victim is touched" not in _skill_md
assert "only after every ordinary non-quota victim is gone" in _skill_md

_fuzz = news_fuzz_check.run(runs=RUNS)
assert _fuzz["violating_cases"] == 0, _fuzz
C.FUZZ = _fuzz

_diff = news_diff_check.run(runs=RUNS)
assert _diff["disagreements"] == 0, _diff
C.DIFF = _diff
