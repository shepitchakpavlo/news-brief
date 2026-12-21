"""news_fuzz_gen.py — random valid-config + candidate-set generator for the fuzz check."""
import random

from news_fuzz_props import LABELS, NICHE_PAT, SEC_PAT, TIERS, WORDS, FX_PAT


def gen(rng):
    """One valid config + candidate set (prep.validate ranges) + synthetic counts."""
    cap = rng.randint(1, 20)
    ceiling = rng.randint(1, cap)
    fx_max = rng.randint(1, cap)
    fx_min = rng.randint(1, fx_max)
    sec_min = rng.randint(1, ceiling)
    has_niche = rng.random() < 0.85
    niche_min = rng.choice([0, 1])
    quotas = {
        "fx": {"pattern": FX_PAT, "min_slots": fx_min, "max_slots": fx_max},
        "security": {"pattern": SEC_PAT, "min_slots": sec_min, "max_slots": ceiling},
        "arbiter": "fx_over_security",
    }
    if has_niche:
        quotas["niche"] = {"pattern": NICHE_PAT, "min_slots": niche_min, "max_slots": 1}
    n = rng.randint(0, 30)
    tiers = [t for t in TIERS if has_niche or t != "niche"]
    tier_seq = [rng.choice(tiers) for _ in range(n)]
    tier_seq.sort(key=lambda t: {"red": 0, "niche": 1, "yellow": 2, "signal": 3, "green": 4}[t])
    names = ["fx", "security"] + (["niche"] if has_niche else [])
    cands = []
    for i in range(n):
        tier = tier_seq[i]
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
        c = {"id": f"c{i}", "tier": tier, "title": title, "tags": tags, "section": "S"}
        if rng.random() < 0.4:
            c["quota"] = [nm for nm in names if rng.random() < 0.4]
        cands.append(c)
    cfg = {"cap": cap, "security_ceiling": ceiling, "quotas": quotas, "labels": LABELS}
    counts = {"articles": n + rng.randint(0, 100), "clusters": n,
              "relevant": rng.randint(min(cap, n), n)}
    return {"candidates": cands, "config": cfg, "counts": counts}


