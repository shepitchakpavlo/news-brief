"""news_validate_feed.py — labels.* and feeds.* type/placeholder validation."""
from __future__ import annotations


def _placeholder_fields(s: str):
    """Поля `{...}` рядка; None = синтаксично битий формат."""
    import string
    try:
        return [f for _, f, _, _ in string.Formatter().parse(s) if f is not None]
    except ValueError:
        return None


def _labels_missing(raw: dict) -> list:
    """Ключі labels.*, яких немає в явно заданому користувачем наборі."""
    def has(path: str) -> bool:
        cur = raw
        for part in path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return False
            cur = cur[part]
        return isinstance(cur, str) and bool(cur.strip())
    from news_defaults import LABEL_KEYS
    return [k for k in LABEL_KEYS if not has(k)]


def validate_labels(labels, present: bool) -> list:
    e = []
    if not isinstance(labels, dict):
        if labels is not None or present:
            e.append(f"`labels`: мапа (отримано {labels!r})")
        return e
    for k in ("no_items", "fact", "so_what", "source", "unverified"):
        if k in labels and (not isinstance(labels[k], str) or not labels[k].strip()):
            e.append(f"`labels.{k}`: непорожній рядок (отримано {labels[k]!r})")
    for grp, keys in (("sections", ("out_of_profile", "recheck", "proposals")),
                      ("footer", ("formula", "cap_all_red", "fx_took_last_slot",
                                  "quota_cluster_cut", "ceiling_reason"))):
        g = labels.get(grp)
        if not isinstance(g, dict):
            e.append(f"`labels.{grp}`: мапа (отримано {g!r})")
            continue
        for k in keys:
            if k in g and (not isinstance(g[k], str) or not g[k].strip()):
                e.append(f"`labels.{grp}.{k}`: непорожній рядок (отримано {g[k]!r})")
    footer = labels.get("footer")
    if isinstance(footer, dict):
        # Placeholders are part of slots.py's footer render contract.
        spec = {
            "formula": ({"X", "K", "Y", "Z", "Z_minus_X"}, True),
            "quota_cluster_cut": ({"reason"}, False),
            "ceiling_reason": ({"security_ceiling"}, False),
            "cap_all_red": (set(), False),
            "fx_took_last_slot": (set(), False),
        }
        for k, (allowed, exact) in spec.items():
            val = footer.get(k)
            if not isinstance(val, str) or not val.strip():
                continue
            fields = _placeholder_fields(val)
            ok = fields is not None and (
                (set(fields) == allowed and len(fields) == len(allowed))
                if exact else set(fields) <= allowed)
            if not ok:
                want = ", ".join("{%s}" % a for a in sorted(allowed)) or "без плейсхолдерів"
                got = "битий формат" if fields is None else ", ".join(
                    "{%s}" % f for f in fields) or "без плейсхолдерів"
                e.append(f"`labels.footer.{k}`: плейсхолдери — {want} "
                         f"(отримано {got})")
    return e


def validate_feeds(feeds) -> list:
    e = []
    if not isinstance(feeds, dict):
        e.append(f"`feeds`: мапа (отримано {feeds!r})")
        return e
    asy = feeds.get("auto_sync", True)
    if not isinstance(asy, bool):
        e.append(f"`feeds.auto_sync`: true або false (отримано {asy!r})")
    fl = feeds.get("feeds", [])
    if not isinstance(fl, list):
        e.append(f"`feeds.feeds`: список мап {{name, url, topic}} (отримано "
                 f"{type(fl).__name__}) — рядок тут не список фідів")
        return e
    for i, it in enumerate(fl):
        if not isinstance(it, dict):
            e.append(f"`feeds.feeds[{i}]`: мапа {{name, url, topic}} (отримано {it!r})")
            continue
        url = it.get("url")
        if not isinstance(url, str) or not url.strip():
            e.append(f"`feeds.feeds[{i}].url`: непорожній рядок (отримано {url!r})")
        elif not url.strip().lower().startswith(("http://", "https://")):
            e.append(f"`feeds.feeds[{i}].url`: лише http:// або https:// (отримано {url!r})")
        nm = it.get("name")
        if not isinstance(nm, str) or not nm.strip():
            e.append(f"`feeds.feeds[{i}].name`: непорожній рядок (отримано {nm!r})")
        tp = it.get("topic")
        if "topic" in it and not isinstance(tp, str):
            e.append(f"`feeds.feeds[{i}].topic`: рядок (отримано {tp!r})")
        elif isinstance(tp, str) and ("<" in tp or ">" in tp):
            e.append(f"`feeds.feeds[{i}].topic`: плейсхолдер `<…>` не замінено "
                     f"({tp!r})")
    return e
