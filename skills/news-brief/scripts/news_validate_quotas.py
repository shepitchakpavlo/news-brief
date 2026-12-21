"""news_validate_quotas.py — quota block validation for news_config.validate()."""
from __future__ import annotations


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate_quotas(quotas, cap=None) -> list:
    """Quotas protect money/security topics; a broken node would silently remove them."""
    e = []
    if not isinstance(quotas, dict):
        return e                      # type already checked by validate()
    for name in ("fx", "security", "niche"):
        if name not in quotas:
            continue
        q = quotas[name]
        if not isinstance(q, dict):
            e.append(f"`quotas.{name}`: мапа з pattern/min_slots/max_slots "
                     f"(отримано {type(q).__name__}) — інакше квота зникає безслідно")
            continue
        pat = q.get("pattern")
        if (not isinstance(pat, list) or not pat
                or not all(isinstance(s, str) and s.strip() for s in pat)):
            e.append(f"`quotas.{name}.pattern`: непорожній список рядків (отримано {pat!r})")
        mn, mx = q.get("min_slots"), q.get("max_slots")
        if not _is_int(mn) or mn < 0:
            e.append(f"`quotas.{name}.min_slots`: ціле ≥ 0 (отримано {mn!r})")
        elif name == "niche" and mn not in (0, 1):
            e.append(f"`quotas.niche.min_slots`: 0 або 1 (отримано {mn})")
        elif name in ("fx", "security") and mn < 1:
            e.append(f"`quotas.{name}.min_slots`: ціле ≥ 1 (отримано {mn}) — 0 (без гарантії) "
                     f"підтримується лише для quotas.niche")
        if not _is_int(mx) or mx < 1:
            e.append(f"`quotas.{name}.max_slots`: ціле ≥ 1 (отримано {mx!r})")
        elif name == "niche" and mx != 1:
            e.append(f"`quotas.niche.max_slots`: мусить бути 1 (отримано {mx}) — "
                     f"один випуск → один пункт, ніколи 2 слоти")
        if _is_int(mn) and _is_int(mx) and mn > mx:
            e.append(f"`quotas.{name}`: min_slots={mn} > max_slots={mx} — гарантія більша "
                     f"за стелю, арифметика слотів невизначена")
        if _is_int(cap) and cap >= 1:
            if _is_int(mn) and mn > cap:
                e.append(f"`quotas.{name}.min_slots`: ≤ cap={cap} (отримано {mn}) — "
                         f"гарантія більша за бюджет дайджесту")
            if _is_int(mx) and mx > cap:
                e.append(f"`quotas.{name}.max_slots`: ≤ cap={cap} (отримано {mx}) — "
                         f"стеля квоти поза бюджетом дайджесту")
        if name == "niche":
            sk = q.get("seen_key")
            if not isinstance(sk, str) or not sk.strip():
                e.append(f"`quotas.niche.seen_key`: непорожній рядок (отримано {sk!r})")
    return e
