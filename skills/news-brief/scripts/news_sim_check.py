#!/usr/bin/env python3
"""Contract suite for news-brief: slot arithmetic, config, finish lifecycle, docs, e2e.

READ-ONLY for all real state: synthetic articles only; temp directories for fixtures.
  python3 scripts/news_sim_check.py [--cap 15] [--ceiling 3] [--light] [--report PATH]

--cap (default 15, ≥ 2) / --ceiling (default 3, ≥ 1, ≤ cap) retarget scenarios A–D.
--light runs fuzz/diff at 300 cases instead of the full 5000 (quick foreground pass).
--report PATH writes one new markdown report ONLY inside tempfile.gettempdir()
(absolute path inside it, no symlinks, never overwrites; otherwise exit 2).
Exit 0 = everything agrees; non-zero = drift.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _report_dest(raw):
    """SDI-4: report only inside the system temp dir, exclusive create, no symlinks."""
    tmp = Path(tempfile.gettempdir()).resolve()
    p = Path(raw).expanduser()
    if not p.is_absolute():
        print(f"news_sim_check: --report має бути абсолютним шляхом у {tmp} (отримано {raw!r})",
              file=sys.stderr)
        return None
    parent = p.parent.resolve()
    if parent != tmp and tmp not in parent.parents:
        print(f"news_sim_check: --report лише всередині {tmp} (отримано {raw!r})",
              file=sys.stderr)
        return None
    if p.is_symlink() or p.exists():
        print(f"news_sim_check: --report {raw!r} уже існує або є симлінком — не перезаписую",
              file=sys.stderr)
        return None
    if not parent.is_dir():
        print(f"news_sim_check: --report: каталог {parent} не існує", file=sys.stderr)
        return None
    return p


def _cli(argv):
    import news_config
    news_config.safe_stdio()
    ap = argparse.ArgumentParser(description="news-brief contract suite (read-only)")
    ap.add_argument("--cap", type=int, default=15, help="canonical cap (A at cap−1, B/C at cap)")
    ap.add_argument("--ceiling", type=int, default=3, help="security ceiling")
    ap.add_argument("--light", action="store_true", help="300 fuzz/diff cases instead of 5000")
    ap.add_argument("--report", help="write markdown report inside the system temp dir")
    a = ap.parse_args(argv)
    if a.cap < 2:
        ap.error("--cap має бути ≥ 2 (сценарій A — це cap−1)")
    if a.ceiling < 1:
        ap.error("--ceiling має бути ≥ 1 (як `security_ceiling` у конфігу)")
    if a.ceiling > a.cap:
        ap.error("--ceiling не може перевищувати --cap")
    dest = None
    if a.report is not None:
        dest = _report_dest(a.report)
        if dest is None:
            raise SystemExit(2)
    return a, dest


ARGS, REPORT_DEST = _cli(sys.argv[1:])

import news_check_cfg as C  # noqa: E402

C.CAP = ARGS.cap
C.CEIL = ARGS.ceiling
C.CANONICAL = ARGS.cap == 15 and ARGS.ceiling == 3
C.RUNS = 300 if ARGS.light else 5000
C.LIGHT = ARGS.light
C.REPORT = REPORT_DEST

# Each module below runs its assertions on import; order matters (shared fixtures live in base).
import news_check_base  # noqa: E402,F401
import news_check_scen  # noqa: E402,F401
import news_check_cli  # noqa: E402,F401
import news_check_reg9  # noqa: E402,F401
import news_check_reg10  # noqa: E402,F401
import news_check_reg11  # noqa: E402,F401
import news_check_selguard  # noqa: E402,F401
import news_check_mark  # noqa: E402,F401
import news_check_date  # noqa: E402,F401
import news_check_noyaml  # noqa: E402,F401
import news_check_fuzz  # noqa: E402,F401
import news_check_r14a  # noqa: E402,F401
import news_check_r14b  # noqa: E402,F401
import news_check_r14c  # noqa: E402,F401
import news_check_r14d  # noqa: E402,F401
import news_check_cli_err  # noqa: E402,F401
import news_check_m2  # noqa: E402,F401
import news_check_m3a  # noqa: E402,F401
import news_check_m3b  # noqa: E402,F401
import news_check_m3c  # noqa: E402,F401
import news_check_m4_prep  # noqa: E402,F401
import news_check_m4_cfg  # noqa: E402,F401
import news_check_m4_finish  # noqa: E402,F401
import news_check_m4_feeds  # noqa: E402,F401
import news_check_m4_slots  # noqa: E402,F401
import news_check_e2e  # noqa: E402,F401
import news_check_docs  # noqa: E402,F401
import news_check_report  # noqa: E402,F401

sys.exit(news_check_report.main())
