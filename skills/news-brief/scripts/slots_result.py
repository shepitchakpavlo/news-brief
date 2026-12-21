"""slots_result.py — validate counts, render footer/concession, build result dict."""
from __future__ import annotations

from slots_core import _fmt


def result(n_items, reds, picks, cut, evicted, concession, counts, cfg, ceiling):
    """Assemble slots.select()'s plain-dict result (footer + labels rendering)."""
    published = reds + picks
    x = len(published)

    def count(pool, q):
        return sum(1 for c in pool if q in c["_q"])

    if counts is None:
        counts = {}
    elif not isinstance(counts, dict):
        raise ValueError(f"`counts` must be an object (got {type(counts).__name__})")
    for key in ("clusters", "articles", "relevant"):
        if key in counts and (not isinstance(counts[key], int)
                              or isinstance(counts[key], bool) or counts[key] < 0):
            raise ValueError(f"`counts.{key}`: integer \u2265 0 (got {counts[key]!r})")
    k = counts.get("clusters", n_items)
    y = counts.get("articles", k)
    z = counts.get("relevant", k)
    if not (x <= z <= k <= y):
        raise ValueError(f"`counts` break X \u2264 Z \u2264 K \u2264 Y: "
                         f"X={x} Z={z} K={k} Y={y}")
    footer = {"X": x, "K": k, "Y": y, "Z": z, "Z_minus_X": z - x}

    labels = (cfg.get("labels") or {}).get("footer") or {}
    if not labels:
        # missing `labels` key → default from assets/config.example.yaml (Config Resolution)
        try:
            import news_config
            labels = (news_config.defaults_from_example().get("labels") or {}).get("footer") or {}
        except ImportError:  # pragma: no cover
            pass
    formula = labels.get("formula")
    if formula:
        footer["formula"] = _fmt(formula, **footer)
    concession_line = None
    if concession:
        if concession["key"] == "quota_cluster_cut":
            reason = _fmt(labels.get("ceiling_reason") or "", security_ceiling=ceiling) \
                if concession["reason_key"] == "ceiling_reason" else "cap-guard"
            concession_line = _fmt(labels.get("quota_cluster_cut") or "", reason=reason)
        else:
            concession_line = labels.get(concession["key"]) or ""

    return {
        "published": [c["id"] for c in published],
        "reds": [c["id"] for c in reds],
        "picks": [c["id"] for c in picks],
        "cut": [c["id"] for c in cut],
        "evicted": [c["id"] for c in evicted],
        "concession": concession,
        "concession_line": concession_line,
        "footer": footer,
        "counts": {n: count(published, n) for n in ("fx", "security", "niche")},
    }
