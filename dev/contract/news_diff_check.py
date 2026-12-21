#!/usr/bin/env python3
"""Seeded differential check for scripts/slots.py — compact independent reference.

Run: python3 scripts/news_diff_check.py [--runs N] [--seed S]
Exit 0 = zero disagreements; 1 = at least one (summary JSON on stdout).
"""
import argparse
import copy
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slots  # noqa: E402
from news_diff_gen import gen_case  # noqa: E402
from news_diff_flags import NAMES, TR, TIERS  # noqa: E402
from news_diff_ref import reference_select  # noqa: E402

def _unused():
    pass


def _norm(c):
    if c is None:
        return None
    if c.get("key") == "quota_cluster_cut":
        return ("quota_cluster_cut", "cap-guard" if c.get("reason_key") == "cap-guard" else "ceiling")
    return (c.get("key"),)


def diff(case):
    got = slots.select(copy.deepcopy(case["candidates"]), copy.deepcopy(case["config"]),
                       copy.deepcopy(case["counts"]))
    ref = reference_select(copy.deepcopy(case["candidates"]), copy.deepcopy(case["config"]),
                           copy.deepcopy(case["counts"]))
    d = []
    if set(ref["published"]) != set(got["published"]):
        d.append("published_set")
    if ref["published"] != got["published"]:
        d.append("published_order")
    if ref["reds"] != got["reds"]:
        d.append("reds")
    if set(ref["picks"]) != set(got["picks"]):
        d.append("picks_set")
    elif ref["picks"] != got["picks"]:
        d.append("picks_order")
    if set(ref["cut"]) != set(got["cut"]):
        d.append("cut_set")
    if set(ref["evicted"]) != set(got["evicted"]):
        d.append("evicted_set")
    if ref["counts"] != got["counts"]:
        d.append("counts")
    if _norm(ref["concession"]) != _norm(got["concession"]):
        d.append("concession")
    if any(ref["footer"][k] != got["footer"].get(k) for k in ("X", "K", "Y", "Z", "Z_minus_X")):
        d.append("footer")
    return d, ref, got


def run(runs=5000, seed=20261220):
    rng = random.Random(seed)
    modes = ("ranked", "unranked", "edge")
    kinds = {}
    bad = 0
    example = None
    for j in range(runs):
        case = gen_case(rng, modes[j % 3])
        try:
            d, ref, got = diff(case)
        except Exception as e:  # noqa: BLE001
            d, ref, got = [f"EXC:{type(e).__name__}:{e}"], None, None
        if d:
            bad += 1
            for k in d:
                kinds[k] = kinds.get(k, 0) + 1
            if example is None:
                example = {"run": j, "diffs": d, "case": case, "reference": ref, "slots": got}
    return {"runs": runs, "seed": seed, "disagreements": bad, "kinds": kinds,
            "example": example}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Seeded differential check for scripts/slots.py")
    ap.add_argument("--runs", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261220)
    args = ap.parse_args(argv)
    out = run(args.runs, args.seed)
    print(json.dumps({k: out[k] for k in ("runs", "seed", "disagreements", "kinds")},
                     ensure_ascii=False))
    return 1 if out["disagreements"] else 0


if __name__ == "__main__":
    sys.exit(main())
