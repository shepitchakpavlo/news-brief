"""slots_core.py — quota matching, tier rank, weakest-victim rule (single owner)."""
from __future__ import annotations

TIER_RANK = {"red": 0, "niche": 1, "yellow": 2, "signal": 3, "green": 4}
QUOTA_NAMES = ("fx", "security", "niche")


def quota_match(title, tags, pattern):
    """Case-insensitive substring match over the cluster's canonical `title + tags`."""
    hay = f"{title or ''} {tags or ''}".lower()
    return any(str(p).strip().lower() in hay for p in pattern or [] if str(p).strip())


def _flags(cand, quotas):
    red = cand.get("tier") == "red"
    niche_cfg = quotas.get("niche") if isinstance(quotas.get("niche"), dict) else None
    if "quota" in cand:
        q = set(cand.get("quota") or []) & set(QUOTA_NAMES)
    else:
        q = {n for n in QUOTA_NAMES
             if isinstance(quotas.get(n), dict)
             and quota_match(cand.get("title"), cand.get("tags"), quotas[n].get("pattern"))}
    if niche_cfg is None:                  # 🟡+ level exists only when quotas.niche is configured
        q.discard("niche")
    elif cand.get("tier") == "niche":
        q.add("niche")                     # 🟡+ is the niche quota's own level
    if red:
        q.discard("niche")                 # niche is the 🟡+ level, never a 🔴 cut case
    return q


def weakest_of(candidates, ids):
    """Weakest id among `ids`: weakest tier first (green → signal → yellow → niche),
    then the LOWEST rank in the ranked order (largest index)."""
    by_id = {c["id"]: c for c in candidates}
    rank = {c["id"]: i for i, c in enumerate(candidates)}
    return max(ids, key=lambda i: (TIER_RANK[by_id[i]["tier"]], rank[i]))


def _int_or(v, default):
    return default if v is None else int(v)


def _fmt(template, **kw):
    """Format a labels.footer.* string; bad placeholders become ValueError (CLI exit 2)."""
    try:
        return template.format(**kw)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"labels.footer.*: invalid placeholder/format ({type(e).__name__}: {e})")
