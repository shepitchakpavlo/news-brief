"""news_diff_ref.py — compact independent reference select() (policy literal)."""
from news_diff_flags import NAMES, TR, TIERS, FX_PAT, SEC_PAT, NICHE_PAT, WORDS, _flags


def reference_select(candidates, config, counts=None):
    cfg = config or {}
    quotas = cfg.get("quotas") or {}
    cap = int(cfg.get("cap", 15))
    ceiling = int(cfg.get("security_ceiling", 3))
    fx = quotas.get("fx") if isinstance(quotas.get("fx"), dict) else {}
    sec = quotas.get("security") if isinstance(quotas.get("security"), dict) else {}
    niche = quotas.get("niche") if isinstance(quotas.get("niche"), dict) else None

    def iv(v, d):
        return d if v is None else int(v)

    fx_max = min(iv(fx.get("max_slots"), cap), cap)
    niche_max = min(iv(niche.get("max_slots"), 1), cap) if niche else 1
    mins = {"fx": iv(fx.get("min_slots"), 1), "security": iv(sec.get("min_slots"), 1),
            "niche": iv(niche.get("min_slots"), 0) if niche else 0}
    limits = {"security": ceiling, "fx": fx_max, "niche": niche_max}

    items = []
    for r, raw in enumerate(candidates):
        c = dict(raw)
        c["_q"] = _flags(c, quotas)
        c["_rank"] = r
        items.append(c)
    by_id = {c["id"]: c for c in items}
    cnt = lambda pool, n: sum(1 for c in pool if n in c["_q"])

    reds = [c for c in items if c["tier"] == "red"]
    guard = reds[cap:]
    reds = reds[:cap]
    ceil_cut = [c for c in reds if "security" in c["_q"]][ceiling:]
    drop = {c["id"] for c in ceil_cut}
    reds = [c for c in reds if c["id"] not in drop]
    fx_cut = [c for c in reds if "fx" in c["_q"]][fx_max:]
    drop = {c["id"] for c in fx_cut}
    reds = [c for c in reds if c["id"] not in drop]
    cut = guard + ceil_cut + fx_cut
    cut_ids = {c["id"] for c in cut}
    guard_ids = {c["id"] for c in guard}
    ceil_ids = {c["id"] for c in ceil_cut}

    free = cap - len(reds)
    picks = []
    used = {n: cnt(reds, n) for n in NAMES}
    for c in items:
        if len(picks) >= free:
            break
        if c["tier"] == "red" or c["id"] in cut_ids:
            continue
        if any(n in c["_q"] and used[n] >= limits[n] for n in NAMES):
            continue
        picks.append(c)
        for n in c["_q"]:
            used[n] += 1
    evicted, evicted_ids = [], set()
    pub = {c["id"] for c in reds + picks}
    cur = {n: cnt(reds + picks, n) for n in NAMES}

    def pools(qn):
        if qn == "fx":
            return [[c for c in picks if not c["_q"]],
                    [c for c in picks if "niche" in c["_q"] and "fx" not in c["_q"]],
                    [c for c in picks if "security" in c["_q"] and "fx" not in c["_q"]
                     and "niche" not in c["_q"]]]
        if qn == "security":
            return [[c for c in picks if not c["_q"]],
                    [c for c in picks if "niche" in c["_q"] and "fx" not in c["_q"]]]
        return [[c for c in picks if not c["_q"]]]

    def ok(target, victim=None):
        n = dict(cur)
        if victim is not None:
            for k in victim["_q"]:
                n[k] -= 1
        for k in target["_q"]:
            n[k] += 1
        return all(n[k] <= limits[k] for k in NAMES)

    def place(qn, target):
        if cap - len(reds) - len(picks) > 0 and ok(target):
            picks.append(target)
            pub.add(target["id"])
            for k in target["_q"]:
                cur[k] += 1
            return True, None
        for pool in pools(qn):
            vics = [c for c in pool if c["id"] != target["id"] and qn not in c["_q"]]
            vics.sort(key=lambda c: (TR[c["tier"]], c["_rank"]), reverse=True)
            for v in vics:
                if not ok(target, v):
                    continue
                picks.remove(v)
                picks.append(target)
                evicted.append(v)
                evicted_ids.add(v["id"])
                pub.discard(v["id"])
                pub.add(target["id"])
                for k in v["_q"]:
                    cur[k] -= 1
                for k in target["_q"]:
                    cur[k] += 1
                return True, v
        return False, None

    def raise_q(qn):
        target_n = min(mins[qn], limits[qn])
        displaced = []
        while cur[qn] < target_n:
            cands = [c for c in items if qn in c["_q"] and c["tier"] != "red"
                     and c["id"] not in cut_ids and c["id"] not in evicted_ids
                     and c["id"] not in pub]
            placed = False
            for c in cands:
                done, victim = place(qn, c)
                if done:
                    placed = True
                    if victim is not None:
                        displaced.append(victim)
                    break
            if not placed:
                break
        return displaced

    def fx_blocks(sec_cands, no_free):
        if not no_free:
            return False
        fx_picks = [c for c in picks if "fx" in c["_q"]]
        rest = [c for c in picks if "fx" not in c["_q"]]
        if not fx_picks:
            return False
        sim = {k: cur[k] - sum(1 for c in fx_picks if k in c["_q"]) for k in NAMES}
        free_after = cap - len(reds) - len(rest)
        for t in sec_cands:
            add = {k: sim[k] + (1 if k in t["_q"] else 0) for k in NAMES}
            if free_after > 0 and all(add[k] <= limits[k] for k in NAMES):
                return True
            for pool in pools("security"):
                for v in rest:
                    if v["id"] == t["id"] or "security" in v["_q"]:
                        continue
                    if not any(v is p for p in pool):
                        continue
                    alt = {k: add[k] - (1 if k in v["_q"] else 0) for k in NAMES}
                    if all(alt[k] <= limits[k] for k in NAMES):
                        return True
        return False

    fx_displaced = raise_q("fx")
    fx_displaced_sec = any("security" in v["_q"] for v in fx_displaced)
    fx_all = [c for c in items if "fx" in c["_q"] and c["tier"] != "red"
              and c["id"] not in cut_ids and c["id"] not in evicted_ids]
    conceded = None
    if cur["fx"] < min(mins["fx"], limits["fx"]) and fx_all and not picks and len(reds) >= cap:
        conceded = "cap_all_red"
    raise_q("security")
    sec_yielded = False
    if cur["security"] < min(mins["security"], limits["security"]):
        sec_cands = [c for c in items if "security" in c["_q"] and c["tier"] != "red"
                     and c["id"] not in cut_ids and c["id"] not in evicted_ids
                     and c["id"] not in pub]
        no_free = len(reds) + len(picks) >= cap
        if fx_displaced_sec and no_free:
            sec_yielded = True
        elif sec_cands and fx_blocks(sec_cands, no_free):
            sec_yielded = True
        elif sec_cands and not picks and len(reds) >= cap:
            conceded = "cap_all_red"
    raise_q("niche")

    q_red = [c for c in cut if ({"security", "fx"} & c["_q"])
             and (c["id"] in guard_ids or c["id"] in ceil_ids)]
    if q_red:
        concession = {"key": "quota_cluster_cut",
                      "reason_key": "cap-guard" if any(c["id"] in guard_ids for c in q_red)
                      else "ceiling_reason"}
    elif sec_yielded:
        concession = {"key": "fx_took_last_slot"}
    elif conceded:
        concession = {"key": "cap_all_red"}
    else:
        concession = None

    published = reds + picks
    x = len(published)
    cin = counts or {}
    k = int(cin.get("clusters", len(items)))
    y = int(cin.get("articles", k))
    z = int(cin.get("relevant", k))
    return {
        "published": [c["id"] for c in published],
        "reds": [c["id"] for c in reds],
        "picks": [c["id"] for c in picks],
        "cut": [c["id"] for c in cut],
        "evicted": [c["id"] for c in evicted],
        "concession": concession,
        "footer": {"X": x, "K": k, "Y": y, "Z": z, "Z_minus_X": z - x},
        "counts": {n: cnt(published, n) for n in NAMES},
    }


