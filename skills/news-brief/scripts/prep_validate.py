"""prep_validate.py — config type/range validation for prep.py.

Returns a list of error strings (empty = config ok); other rules live in references/config.md.
"""
from __future__ import annotations

from prep_config import ADAPTERS, ARBITERS, DELIVERY_TARGETS


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate(cfg: dict) -> list:
    """Types and ranges of keys; returns errors (empty = ok). `cap` is an integer ≥ 1."""
    e = []
    cap = cfg.get("cap")
    if not _is_int(cap) or cap < 1:
        e.append(f"`cap`: an integer ≥ 1 (got {cap!r})")
    ceil = cfg.get("security_ceiling")
    if not _is_int(ceil) or ceil < 0:
        e.append(f"`security_ceiling`: an integer ≥ 0 (got {ceil!r})")
    elif _is_int(cap) and cap >= 1 and ceil > cap:
        e.append(f"`security_ceiling`: ≤ cap={cap}, because the ceiling cannot exceed the budget "
                 f"(got {ceil})")
    fh = cfg.get("freshness_hours")
    if isinstance(fh, bool) or not isinstance(fh, (int, float)) or fh <= 0:
        e.append(f"`freshness_hours`: a number > 0 (got {fh!r})")
    lang = cfg.get("language")
    if not isinstance(lang, str) or not lang.strip():
        e.append(f"`language`: a non-empty string (got {lang!r})")
    secs = cfg.get("sections")
    if (not isinstance(secs, list) or not secs
            or not all(isinstance(s, str) and s.strip() for s in secs)):
        e.append(f"`sections`: a non-empty list of strings (got {secs!r})")
    src = cfg.get("sources")
    if not isinstance(src, dict):
        e.append(f"`sources`: a mapping (got {src!r})")
    elif src.get("adapter") not in ADAPTERS:
        why = (" — direct feeds by URL are read by the `rss-feeds` skill in topic/urls modes; "
               "the schema has no key for them") if src.get("adapter") == "rss" else ""
        e.append(f"`sources.adapter`: blogwatcher or none (got {src.get('adapter')!r}){why}")
    quotas = cfg.get("quotas")
    if not isinstance(quotas, dict):
        e.append(f"`quotas`: a mapping (got {quotas!r})")
    else:
        arb = quotas.get("arbiter")
        if arb not in ARBITERS:
            e.append(f"`quotas.arbiter`: one of {sorted(ARBITERS)} (got {arb!r}) — "
                     f"the skill implements no other value, so accepting it means silently "
                     f"running against the config")
        sec_q = quotas.get("security")
        if isinstance(sec_q, dict):
            smax = sec_q.get("max_slots")
            if _is_int(smax) and _is_int(ceil) and smax != ceil:
                e.append(f"`quotas.security.max_slots`: must equal `security_ceiling`={ceil} "
                         f"(got {smax}) — it is the same limit; two different numbers make "
                         f"the behaviour undefined")
    labels = cfg.get("labels")
    if labels is not None and not isinstance(labels, dict):
        e.append(f"`labels`: a mapping (got {labels!r})")
    dl = cfg.get("delivery")
    if not isinstance(dl, dict):
        e.append(f"`delivery`: a mapping (got {dl!r})")
    else:
        tgt = str(dl.get("target") or "")
        tg_ok = tgt.startswith("telegram:") and tgt[len("telegram:"):].strip().isdigit()
        if not (tgt in DELIVERY_TARGETS or tg_ok):
            e.append(f"`delivery.target`: {' | '.join(DELIVERY_TARGETS)} or telegram:<numeric id> "
                     f"(got {tgt!r}) — an unknown value may send the digest "
                     f"to someone else's chat")
    e.extend(validate_quotas(quotas))
    return e


def validate_quotas(quotas) -> list:
    """Quotas protect money/security topics; a broken node would silently remove them."""
    e = []
    if not isinstance(quotas, dict):
        return e                      # type already checked above
    for name in ("fx", "security", "niche"):
        if name not in quotas:
            continue
        q = quotas[name]
        if not isinstance(q, dict):
            e.append(f"`quotas.{name}`: a mapping with pattern/min_slots/max_slots "
                     f"(got {type(q).__name__}) — otherwise the quota vanishes without a trace")
            continue
        pat = q.get("pattern")
        if pat is not None and (not isinstance(pat, list) or not pat
                                or not all(isinstance(s, str) and s.strip() for s in pat)):
            e.append(f"`quotas.{name}.pattern`: a non-empty list of strings (got {pat!r})")
        mn, mx = q.get("min_slots"), q.get("max_slots")
        if mn is not None and (not _is_int(mn) or mn < 0):
            e.append(f"`quotas.{name}.min_slots`: an integer ≥ 0 (got {mn!r})")
        if mx is not None and (not _is_int(mx) or mx < 1):
            e.append(f"`quotas.{name}.max_slots`: an integer ≥ 1 (got {mx!r})")
        if _is_int(mn) and _is_int(mx) and mn > mx:
            e.append(f"`quotas.{name}`: min_slots={mn} > max_slots={mx} — the guarantee exceeds "
                     f"the ceiling, slot arithmetic is undefined")
    return e
