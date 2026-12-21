"""news_check_report.py — final report, summary lines, nested CLI self-invocations."""
from __future__ import annotations

import os
import subprocess
import sys

import news_check_cfg as C
from news_check_base import ART, _cands
from news_check_emit import emit
from news_check_scen import A_order, AP, BP, CP, DP, D_order, C_order
from news_check_scen import B_order
from news_check_util import SCRIPTS
from reader_env import env_map


def main() -> int:
    rep = ["# news-brief contract suite (self-check report)", ""]
    rep += emit(AP, ART, len(A_order), "A — cap−1, 13 red + FX slot",
                ["Synthetic tiers; arithmetic only (ranking is agent-side)."])
    rep += [""] + emit(BP, ART, len(B_order), "B — cap, cap+2 red, > ceiling security",
                       ["Security ceiling cuts reds; refill honours every ceiling."])
    rep += [""] + emit(CP, ART, len(C_order), "C — FX red cluster cut by cap guard", [])
    rep += [""] + emit(DP, ART, len(D_order), "D — arbiter fx_over_security", [])
    report = "\n".join(rep) + "\n"
    assert C.FUZZ["violating_cases"] == 0 and C.FUZZ["runs"] == C.RUNS, C.FUZZ
    assert C.DIFF["disagreements"] == 0 and C.DIFF["runs"] == C.RUNS, C.DIFF
    if C.REPORT is not None:
        try:
            with open(C.REPORT, "x", encoding="utf-8") as f:
                f.write(report)
        except OSError as e:
            print(f"news_sim_check: --report не записано: {e}", file=sys.stderr)
            return 2
        print("report:", C.REPORT)
    print("params: cap", C.CAP, "ceiling", C.CEIL, "| canonical asserts:", C.CANONICAL,
          "| runs:", C.RUNS, "| diff disagreements:", C.DIFF["disagreements"], "/", C.DIFF["runs"])
    print("A:", AP["X"], "reds", len(AP["reds"]), "| line:", AP["line"])
    print("B:", BP["X"], "reds", len(BP["reds"]), "cut", BP["cut"], "picks", BP["picks"],
          "| line:", BP["line"])
    print("C:", CP["X"], "reds", len(CP["reds"]), "cut", CP["cut"], "| line:", CP["line"])
    print("D:", DP["X"], "reds", len(DP["reds"]), "picks", DP["picks"], "| line:", DP["line"])
    print("bytes:", len(report))

    if C.CANONICAL and not C.LIGHT:
        me = os.path.abspath(os.path.join(SCRIPTS, "news_sim_check.py"))
        ok4 = subprocess.run([sys.executable, me, "--cap", "15", "--ceiling", "4", "--light"],
                             capture_output=True, text=True, env=env_map())
        assert ok4.returncode == 0, (
            "регрес: --ceiling 4 має проходити", ok4.returncode, ok4.stderr[-400:])
        bad0 = subprocess.run([sys.executable, me, "--ceiling", "0"],
                              capture_output=True, text=True, env=env_map())
        assert bad0.returncode == 2 and "Traceback" not in bad0.stderr, (
            "регрес: --ceiling 0 має бути чистою помилкою argparse, не traceback",
            bad0.returncode, bad0.stderr[-400:])
        bad_gt = subprocess.run([sys.executable, me, "--cap", "2", "--ceiling", "3"],
                                capture_output=True, text=True, env=env_map())
        assert bad_gt.returncode == 2 and "Traceback" not in bad_gt.stderr, (
            "регрес: --ceiling > --cap має бути чистою помилкою argparse, не traceback",
            bad_gt.returncode, bad_gt.stderr[-400:])
        rr = os.path.join(os.path.dirname(os.path.join(SCRIPTS, "info.txt")), "escape.md")
        bad_rep = subprocess.run([sys.executable, me, "--cap", "2", "--ceiling", "1",
                                  "--report", rr], capture_output=True, text=True, env=env_map())
        assert bad_rep.returncode == 2 and not os.path.exists(rr), (
            "регрес: --report поза temp dir має бути exit 2", bad_rep.returncode)
    return 0
