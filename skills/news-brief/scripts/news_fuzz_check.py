#!/usr/bin/env python3
"""Seeded invariant + metamorphic fuzz for scripts/slots.py — stdlib only, READ-ONLY.

Run: python3 scripts/news_fuzz_check.py [--runs N] [--seed S]
Exit 0 = zero violations; 1 = at least one violation (summary JSON on stdout).
"""
import argparse
import copy
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slots  # noqa: E402
from news_fuzz_gen import gen  # noqa: E402
from news_fuzz_props import (LABELS, TIERS, WORDS, FX_PAT, SEC_PAT, NICHE_PAT,  # noqa: E402,F401
                             _limits, _mins, _victim_pools, check_result)

def _sig(r):
    return (tuple(r["published"]), tuple(r["reds"]), tuple(r["picks"]), tuple(r["cut"]),
            tuple(r["evicted"]), r["counts"].get("fx"), r["counts"].get("security"),
            r["counts"].get("niche"), json.dumps(r["concession"], sort_keys=True),
            r["concession_line"])


def check_meta(case, r, rng):
    """Metamorphic properties implied by the policy (see module docstring)."""
    v = []
    cands, cfg, counts = case["candidates"], case["config"], case["counts"]

    # M1: quota-list / pattern-list order and title/tags/pattern case are not semantic
    c2 = copy.deepcopy(case)
    for cand in c2["candidates"]:
        if isinstance(cand.get("quota"), list):
            rng.shuffle(cand["quota"])
        cand["title"] = (cand.get("title") or "").upper()
        cand["tags"] = (cand.get("tags") or "").upper()
    q = c2["config"].get("quotas") or {}
    for name in slots.QUOTA_NAMES:
        block = q.get(name)
        if isinstance(block, dict) and isinstance(block.get("pattern"), list):
            rng.shuffle(block["pattern"])
            block["pattern"] = [str(p).upper() for p in block["pattern"]]
    if _sig(slots.select(c2["candidates"], c2["config"], c2["counts"])) != _sig(r):
        v.append("order_permutation_invariance")

    # M2: raising cap by one never lowers X
    new_cap = int(cfg.get("cap", 15)) + 1
    c3 = copy.deepcopy(case)
    c3["config"]["cap"] = new_cap
    cnt3 = c3.get("counts")
    if isinstance(cnt3, dict) and isinstance(cnt3.get("clusters"), int) \
            and not isinstance(cnt3.get("clusters"), bool):
        k3 = cnt3["clusters"]
        z3 = cnt3.get("relevant", k3)
        if isinstance(z3, int) and not isinstance(z3, bool):
            cnt3["relevant"] = min(k3, max(z3, new_cap + 1))  # keep X <= Z valid for cap+1
    r3 = slots.select(c3["candidates"], c3["config"], cnt3)
    if r3["footer"]["X"] < r["footer"]["X"]:
        v.append("cap_monotonic_X")
    for x in check_result(c3["candidates"], c3["config"], c3["counts"], r3):
        v.append("cap+1:" + x)

    # M3: appending a lower-ranked ordinary non-quota candidate never evicts a higher-ranked
    # published candidate (quota candidates may legitimately evict; candidate order is rank)
    last_rank = slots.TIER_RANK[cands[-1]["tier"]] if cands else -1
    tiers = [t for t in ("yellow", "signal", "green") if slots.TIER_RANK[t] >= last_rank]
    if tiers:
        newc = {"id": "zz_append", "tier": rng.choice(tiers),
                "title": "звичайна новина", "tags": "", "section": "S"}
        if not slots._flags(newc, cfg.get("quotas") or {}):
            c4 = copy.deepcopy(case)
            c4["candidates"].append(newc)
            c4["counts"] = {"articles": int(counts.get("articles", 0)) + 1,
                            "clusters": len(c4["candidates"]),
                            "relevant": len(c4["candidates"])}
            r4 = slots.select(c4["candidates"], c4["config"], c4["counts"])
            if (set(r["published"]) - set(r4["published"])) - {newc["id"]}:
                v.append("append_lower_ranked_evicts_higher")
            for x in check_result(c4["candidates"], c4["config"], c4["counts"], r4):
                v.append("append:" + x)
    return v


def check_case(case):
    snapshot = copy.deepcopy(case["candidates"])
    r1 = slots.select(case["candidates"], case["config"], case["counts"])
    r2 = slots.select(case["candidates"], case["config"], case["counts"])
    v = []
    if case["candidates"] != snapshot:
        v.append("input_mutated")
    if r1 != r2:
        v.append("idempotence")
    return v + check_result(case["candidates"], case["config"], case["counts"], r1), r1


def run(runs=5000, seed=20261220):
    rng = random.Random(seed)
    bad = 0
    kinds = {}
    example = None
    for j in range(runs):
        case = gen(rng)
        try:
            v, r = check_case(case)
            if r is not None:
                v += check_meta(case, r, rng)
        except Exception as e:  # noqa: BLE001
            v, r = [f"EXC:{type(e).__name__}"], None
        if v:
            bad += 1
            for k in v:
                kinds[k] = kinds.get(k, 0) + 1
            if example is None:
                example = {"run": j, "violations": v, "case": case, "result": r}
    return {"runs": runs, "seed": seed, "violating_cases": bad,
            "kinds": kinds, "example": example}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Seeded invariant fuzz for scripts/slots.py")
    ap.add_argument("--runs", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261220)
    args = ap.parse_args(argv)
    out = run(args.runs, args.seed)
    print(json.dumps({k: out[k] for k in ("runs", "seed", "violating_cases", "kinds")},
                     ensure_ascii=False))
    return 1 if out["violating_cases"] else 0


if __name__ == "__main__":
    sys.exit(main())
