"""news_fuzz_props.py — fuzz case generator + result invariants for slots.py."""
import copy
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slots  # noqa: E402

TIERS = ["red", "niche", "yellow", "signal", "green"]
FX_PAT = ["курс", "євро", "долар", "тариф", "податок", "зарплат", "грн"]
SEC_PAT = ["обстріл", "удар", "безпека", "війна", "енерг"]
NICHE_PAT = ["release", "реліз", "major"]
WORDS = FX_PAT + SEC_PAT + NICHE_PAT + ["інше", "погода", "спорт", "ринок", "банк"]
LABELS = {"footer": {
    "formula": "відібрано {X} з {K} кластерів (зі {Y} статей; релевантних кластерів {Z}; відсіяно {Z_minus_X})",
    "cap_all_red": "квота FX/безпеки поступилася: cap повністю 🔴",
    "fx_took_last_slot": "квота безпеки поступилася: останній слот пішов FX",
    "quota_cluster_cut": "квота FX/безпеки поступилася: 🔴-кластер квоти вирізано ({reason})",
    "ceiling_reason": "стеля безпеки ≤{security_ceiling}",
}}


def _limits(cfg):
    q = cfg.get("quotas") or {}
    cap = int(cfg.get("cap", 15))
    fx = q.get("fx") if isinstance(q.get("fx"), dict) else {}
    niche = q.get("niche") if isinstance(q.get("niche"), dict) else None
    return {
        "security": int(cfg.get("security_ceiling", 3)),
        "fx": min(int(fx.get("max_slots", cap) if fx.get("max_slots") is not None else cap), cap),
        "niche": min(int(niche.get("max_slots", 1) if niche.get("max_slots") is not None else 1), cap)
        if niche else 1,
    }


def _mins(cfg):
    q = cfg.get("quotas") or {}
    fx = q.get("fx") if isinstance(q.get("fx"), dict) else {}
    sec = q.get("security") if isinstance(q.get("security"), dict) else {}
    niche = q.get("niche") if isinstance(q.get("niche"), dict) else None
    return {
        "fx": int(fx["min_slots"]) if fx.get("min_slots") is not None else (1 if fx else 0),
        "security": int(sec["min_slots"]) if sec.get("min_slots") is not None else (1 if sec else 0),
        "niche": int(niche["min_slots"]) if niche and niche.get("min_slots") is not None else 0,
    }


def _victim_pools(qname, picks, flags):
    """Victim ids allowed for quota qname's guarantee, in policy priority order."""
    if qname == "fx":
        return [[i for i in picks if not flags[i]],
                [i for i in picks if "niche" in flags[i] and "fx" not in flags[i]],
                [i for i in picks if "security" in flags[i] and "fx" not in flags[i]
                 and "niche" not in flags[i]]]
    if qname == "security":
        return [[i for i in picks if not flags[i]],
                [i for i in picks if "niche" in flags[i] and "fx" not in flags[i]]]
    return [[i for i in picks if not flags[i]]]


def check_result(candidates, cfg, counts, result):
    """Return the list of invariant violations for one slots.select() result."""
    v = []
    cap = int(cfg.get("cap", 15))
    quotas = cfg.get("quotas") or {}
    limits = _limits(cfg)
    flags = {c["id"]: slots._flags(c, quotas) for c in candidates}
    tiers = {c["id"]: c.get("tier") for c in candidates}
    pub, reds, picks = result["published"], result["reds"], result["picks"]
    cut, ev = result["cut"], result["evicted"]
    pubset, cutset, evset = set(pub), set(cut), set(ev)

    if len(pub) > cap:
        v.append("published>cap")
    if len(pub) != len(set(pub)):
        v.append("duplicate_published")
    if pub != reds + picks:
        v.append("published!=reds+picks")
    if pubset & cutset:
        v.append("cut_republished")
    if pubset & evset:
        v.append("evicted_published")
    if len(cut) != len(set(cut)):
        v.append("duplicate_cut")
    if cutset & evset:
        v.append("cut_evicted")
    rc = result.get("counts") or {}
    for name in slots.QUOTA_NAMES:
        if rc.get(name, 0) > limits[name]:
            v.append(f"{name}>{'ceiling' if name == 'security' else 'max_slots'}")
    f = result["footer"]
    x, k, y, z = f["X"], f["K"], f["Y"], f["Z"]
    if x != len(pub):
        v.append("X!=len(published)")
    if not (x <= z <= k <= y):
        v.append("X<=Z<=K<=Y")
    if f["Z_minus_X"] != z - x:
        v.append("dropped!=Z-X")
    line = result.get("concession_line")
    if result.get("concession") is None:
        if line not in (None, ""):
            v.append("line_without_concession")
    elif not line:
        v.append("concession_without_line")

    # guarantees: violation only when a min_slots miss is avoidable under the policy
    mins = _mins(cfg)

    def caps_ok(cid, victim_id=None):
        new = dict(rc)
        if victim_id is not None:
            for n in flags[victim_id]:
                new[n] -= 1
        for n in flags[cid]:
            new[n] += 1
        return all(new[n] <= limits[n] for n in slots.QUOTA_NAMES)

    for qname in slots.QUOTA_NAMES:
        mn = mins[qname]
        if mn <= 0:
            continue
        surviving = [c["id"] for c in candidates
                     if qname in flags[c["id"]] and c["id"] not in cutset
                     and c["id"] not in evset]
        desired = min(mn, len(surviving))
        if rc.get(qname, 0) >= desired:
            continue
        for cid in surviving:
            if cid in pubset or tiers[cid] == "red":
                continue
            addable = False
            if len(pub) < cap and caps_ok(cid):
                addable = True
            else:
                # With a free slot too, an allowed victim eviction is a valid placement
                # (the free slot can be blocked by another quota's hard cap).
                for pool in _victim_pools(qname, picks, flags):
                    for vid in pool:
                        if vid == cid or qname in flags[vid]:
                            continue
                        if caps_ok(cid, vid):
                            addable = True
                            break
                    if addable:
                        break
            if addable:
                v.append(f"{qname}_min_slots")
                break
    return v


