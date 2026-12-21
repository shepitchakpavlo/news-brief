"""slots_select.py — apply the Slot Budget to a ranked candidate list."""
from __future__ import annotations

from slots_core import QUOTA_NAMES, TIER_RANK, _flags, _int_or
from slots_quota import QuotaEngine
from slots_result import result


def select(candidates, config, counts=None):
    """Apply the Slot Budget to a ranked candidate list. Returns a plain dict."""
    cfg = config or {}
    quotas = cfg.get("quotas") or {}
    cap = int(cfg.get("cap", 15))
    ceiling = int(cfg.get("security_ceiling", 3))
    fx_cfg = quotas.get("fx") if isinstance(quotas.get("fx"), dict) else {}
    sec_cfg = quotas.get("security") if isinstance(quotas.get("security"), dict) else {}
    niche_cfg = quotas.get("niche") if isinstance(quotas.get("niche"), dict) else None
    fx_max = min(_int_or(fx_cfg.get("max_slots"), cap), cap)
    niche_max = min(_int_or(niche_cfg.get("max_slots"), 1), cap) if niche_cfg else 1
    mins = {"fx": _int_or(fx_cfg.get("min_slots"), 1),
            "security": _int_or(sec_cfg.get("min_slots"), 1),
            "niche": _int_or(niche_cfg.get("min_slots"), 0) if niche_cfg else 0}
    limits = {"security": ceiling, "fx": fx_max, "niche": niche_max}
    if cap < 1 or ceiling < 0:
        raise ValueError(f"cap must be >= 1 and security_ceiling >= 0 (got {cap}/{ceiling})")

    items = []
    for rank, raw in enumerate(candidates):
        if not isinstance(raw, dict):
            raise ValueError(f"candidate #{rank}: must be an object (got {type(raw).__name__})")
        c = dict(raw)
        if c.get("tier") not in TIER_RANK:
            raise ValueError(f"candidate {c.get('id')!r}: unknown tier {c.get('tier')!r}")
        cid = c.get("id")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError(f"candidate {cid!r}: `id` must be a non-empty string")
        for field in ("title", "tags", "section"):
            if field in c and not isinstance(c[field], str):
                raise ValueError(f"candidate {cid!r}: `{field}` must be a string "
                                 f"(got {type(c[field]).__name__})")
        if "quota" in c:
            if (not isinstance(c["quota"], list)
                    or any(not isinstance(q, str) for q in c["quota"])):
                raise ValueError(f"candidate {c.get('id')!r}: `quota` must be a list of quota names")
            unknown = [q for q in c["quota"] if q not in QUOTA_NAMES]
            if unknown:
                raise ValueError(f"candidate {c.get('id')!r}: unknown quota name(s) "
                                 f"{unknown!r} (allowed: {', '.join(QUOTA_NAMES)})")
        c["_q"] = _flags(c, quotas)
        c["_rank"] = rank
        items.append(c)
    ids = [c["id"] for c in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate candidate id")

    # (a) cap guard: trim reds to cap, lowest ranked first (reds are already in rank order)
    reds = [c for c in items if c["tier"] == "red"]
    guard_cut = reds[cap:]
    reds = reds[:cap]
    # (b) security ceiling on the survivors of (a)
    ceil_cut = [c for c in reds if "security" in c["_q"]][ceiling:]
    drop = {c["id"] for c in ceil_cut}
    reds = [c for c in reds if c["id"] not in drop]
    # (c) FX ceiling on the survivors of (a)-(b)
    fx_cut = [c for c in reds if "fx" in c["_q"]][fx_max:]
    drop = {c["id"] for c in fx_cut}
    reds = [c for c in reds if c["id"] not in drop]
    cut = guard_cut + ceil_cut + fx_cut
    cut_ids = {c["id"] for c in cut}
    guard_ids = {c["id"] for c in guard_cut}
    ceil_ids = {c["id"] for c in ceil_cut}

    # refill from the ranked order, honouring every ceiling; cut items never return
    free = cap - len(reds)
    picks = []
    used = {n: sum(1 for c in reds if n in c["_q"]) for n in QUOTA_NAMES}
    for c in items:
        if len(picks) >= free:
            break
        if c["tier"] == "red" or c["id"] in cut_ids:
            continue
        if any(n in c["_q"] and used[n] >= limits[n] for n in QUOTA_NAMES):
            continue
        picks.append(c)
        for n in c["_q"]:
            used[n] += 1

    eng = QuotaEngine(items, reds, picks, cap, limits, mins, cut_ids)

    # FX quota guarantee first (arbiter fx_over_security), then security, then niche.
    fx_displaced = eng.raise_quota("fx")
    fx_displaced_security = any("security" in v["_q"] for v in fx_displaced)
    fx_all = [c for c in items if "fx" in c["_q"] and c["tier"] != "red"
              and c["id"] not in cut_ids and c["id"] not in eng.evicted_ids]
    conceded = None
    if eng.cur["fx"] < min(mins["fx"], limits["fx"]) and fx_all and not picks \
            and len(reds) >= cap:
        conceded = "cap_all_red"                # every remaining slot is red

    eng.raise_quota("security")
    sec_yielded = False
    if eng.cur["security"] < min(mins["security"], limits["security"]):
        sec_cands = [c for c in items if "security" in c["_q"] and c["tier"] != "red"
                     and c["id"] not in cut_ids and c["id"] not in eng.evicted_ids
                     and c["id"] not in eng.published_ids]
        no_free = len(reds) + len(picks) >= cap   # a concession needs a contested slot
        if fx_displaced_security and no_free:
            sec_yielded = True
        elif sec_cands and eng.fx_blocks_security(sec_cands, no_free):
            sec_yielded = True
        elif sec_cands and not picks and len(reds) >= cap:
            conceded = "cap_all_red"

    eng.raise_quota("niche")

    # concession: exactly one, precedence (iii) quota_cluster_cut > (i) > (ii).
    # FX-ceiling cuts are NOT a concession; only cap-guard / security-ceiling cuts are.
    quota_red_cut = [c for c in cut if ("security" in c["_q"] or "fx" in c["_q"])
                     and (c["id"] in guard_ids or c["id"] in ceil_ids)]
    if quota_red_cut:
        reason_key = "cap-guard" if any(c["id"] in guard_ids for c in quota_red_cut) else "ceiling_reason"
        concession = {"key": "quota_cluster_cut", "reason_key": reason_key}
    elif sec_yielded:
        concession = {"key": "fx_took_last_slot"}
    elif conceded:
        concession = {"key": "cap_all_red"}
    else:
        concession = None

    return result(len(items), reds, picks, cut, eng.evicted, concession, counts,
                  cfg, ceiling)
