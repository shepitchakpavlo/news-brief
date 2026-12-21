"""news_diff_flags.py — shared constants + flag predicate for the differential check."""
TIERS = ["red", "niche", "yellow", "signal", "green"]
TR = {t: i for i, t in enumerate(TIERS)}
FX_PAT = ["курс", "євро", "долар", "тариф", "податок", "зарплат", "грн"]
SEC_PAT = ["обстріл", "удар", "безпека", "війна", "енерг"]
NICHE_PAT = ["release", "реліз", "major"]
WORDS = FX_PAT + SEC_PAT + NICHE_PAT + ["інше", "погода", "спорт", "ринок", "банк"]
NAMES = ("fx", "security", "niche")


def _flags(c, quotas):
    niche_cfg = quotas.get("niche") if isinstance(quotas.get("niche"), dict) else None
    if "quota" in c:
        q = set(c.get("quota") or []) & set(NAMES)
    else:
        hay = f"{c.get('title') or ''} {c.get('tags') or ''}".lower()
        q = {n for n in NAMES if isinstance(quotas.get(n), dict) and any(
            str(p).strip().lower() in hay for p in (quotas[n].get("pattern") or [])
            if str(p).strip())}
    if niche_cfg is None:
        q.discard("niche")
    elif c.get("tier") == "niche":
        q.add("niche")
    if c.get("tier") == "red":
        q.discard("niche")
    return q


