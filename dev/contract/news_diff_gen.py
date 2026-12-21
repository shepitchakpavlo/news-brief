"""news_diff_gen.py — seeded case generator for the differential check."""
import random

from news_diff_flags import FX_PAT, NICHE_PAT, SEC_PAT, TIERS, TR, WORDS


def gen_case(rng, mode):
    cap = rng.randint(1, 8)
    ceiling = rng.randint(1, cap)
    fx_max = rng.randint(1, cap)
    fx_min = rng.randint(1, fx_max)
    sec_min = rng.randint(1, ceiling)
    has_niche = rng.random() < 0.75
    quotas = {
        "fx": {"pattern": FX_PAT, "min_slots": fx_min, "max_slots": fx_max},
        "security": {"pattern": SEC_PAT, "min_slots": sec_min, "max_slots": ceiling},
        "arbiter": "fx_over_security",
    }
    if has_niche:
        quotas["niche"] = {"pattern": NICHE_PAT, "min_slots": rng.choice([0, 1]), "max_slots": 1}
    if mode == "edge":
        r = rng.random()
        if r < 0.15:
            quotas.pop("fx", None)
        elif r < 0.3:
            quotas.pop("security", None)
        elif r < 0.4:
            quotas.pop("niche", None)
        if rng.random() < 0.15 and "fx" in quotas:
            quotas["fx"].pop("min_slots", None)
        if rng.random() < 0.15 and "security" in quotas:
            quotas["security"].pop("min_slots", None)
    n = rng.randint(0, 16)
    pool_t = [t for t in TIERS if has_niche or t != "niche"]
    tiers = [rng.choice(pool_t) for _ in range(n)]
    if mode != "unranked":
        tiers.sort(key=lambda t: TR[t])
    names = ["fx", "security"] + (["niche"] if has_niche else [])
    cands = []
    for i in range(n):
        r = rng.random()
        if r < 0.18:                       # niche victim / pick frequently present
            title = "реліз " + " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 4)))
        elif r < 0.40:                     # security candidate (needs its own guarantee)
            title = "обстріл " + " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 4)))
        elif r < 0.55:                     # FX candidate
            title = "курс " + " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 4)))
        else:
            title = " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 5)))
        tags = " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 3)))
        c = {"id": f"c{i}", "tier": tiers[i], "title": title, "tags": tags, "section": "S"}
        if rng.random() < 0.4:
            c["quota"] = [nm for nm in names if rng.random() < 0.4]
        cands.append(c)
    cfg = {"cap": cap, "security_ceiling": ceiling, "quotas": quotas}
    counts = {"articles": n + rng.randint(0, 100), "clusters": n,
              "relevant": rng.randint(min(cap, n), n)}
    return {"candidates": cands, "config": cfg, "counts": counts}


