"""news_validate.py — canonical config validation (types, ranges, cross-key rules)."""
from __future__ import annotations

import math
import re

from news_defaults import ADAPTERS, ARBITERS, DELIVERY_TARGETS, QUOTA_NAMES  # noqa: F401
from news_util import yaml_missing_msg  # noqa: F401
from news_validate_feed import (_labels_missing, _placeholder_fields,  # noqa: F401
                                validate_feeds, validate_labels)
from news_validate_quotas import _is_int, validate_quotas


def validate(cfg: dict) -> list:
    """Types and ranges of keys. Returns a list of errors (empty = config ok).

    `cap` is an integer >= 1: zero/fractional/string would publish an empty digest.
    """
    e = []
    ver = cfg.get("version")
    if not _is_int(ver) or ver != 1:
        e.append(f"`version`: підтримується лише 1 (отримано {ver!r}) — версія схеми "
                 f"змінюється лише разом зі скілом")
    cap = cfg.get("cap")
    if not _is_int(cap) or cap < 1:
        e.append(f"`cap`: ціле ≥ 1 (отримано {cap!r})")
    ceil = cfg.get("security_ceiling")
    if not _is_int(ceil) or ceil < 1:
        e.append(f"`security_ceiling`: ціле ≥ 1 (отримано {ceil!r}) — 0 неможливе: "
                 f"`quotas.security.max_slots` теж мусить бути ≥ 1")
    elif _is_int(cap) and cap >= 1 and ceil > cap:
        e.append(f"`security_ceiling`: ≤ cap={cap}, бо стеля не може перевищувати бюджет "
                 f"(отримано {ceil})")
    fh = cfg.get("freshness_hours")
    if (isinstance(fh, bool) or not isinstance(fh, (int, float))
            or (isinstance(fh, float) and not math.isfinite(fh)) or fh <= 0):
        e.append(f"`freshness_hours`: число > 0 (отримано {fh!r})")
    lang = cfg.get("language")
    if not isinstance(lang, str) or not lang.strip():
        e.append(f"`language`: непорожній рядок (отримано {lang!r})")
    secs = cfg.get("sections")
    if (not isinstance(secs, list) or not secs
            or not all(isinstance(s, str) and s.strip() for s in secs)):
        e.append(f"`sections`: непорожній список рядків (отримано {secs!r})")
    elif any("<" in s or ">" in s for s in secs):
        e.append(f"`sections`: плейсхолдер `<…>` не замінено ({secs!r})")
    src = cfg.get("sources")
    if not isinstance(src, dict):
        e.append(f"`sources`: мапа (отримано {src!r})")
    else:
        if src.get("adapter") not in ADAPTERS:
            why = (" — прямі стрічки за URL читає скіл `rss-feeds` у режимах topic/urls; "
                   "у схемі для них немає ключа") if src.get("adapter") == "rss" else ""
            e.append(f"`sources.adapter`: blogwatcher або none (отримано {src.get('adapter')!r}){why}")
        bw_bin = src.get("bw_bin")
        if not isinstance(bw_bin, str):
            e.append(f"`sources.bw_bin`: рядок шляху або \"\" (отримано {bw_bin!r})")
        bw_db = src.get("bw_db")
        if not isinstance(bw_db, str) or not bw_db.strip():
            e.append(f"`sources.bw_db`: непорожній рядок шляху (отримано {bw_db!r})")
    quotas = cfg.get("quotas")
    if not isinstance(quotas, dict):
        e.append(f"`quotas`: мапа (отримано {quotas!r})")
    else:
        arb = quotas.get("arbiter")
        if arb not in ARBITERS:
            e.append(f"`quotas.arbiter`: одне з {sorted(ARBITERS)} (отримано {arb!r}) — "
                     f"інше значення скіл не реалізує, тож приймати його означає тихо "
                     f"працювати всупереч конфігу")
        sec_q = quotas.get("security")
        if isinstance(sec_q, dict):
            smax = sec_q.get("max_slots")
            if smax != ceil:
                e.append(f"`quotas.security.max_slots`: мусить дорівнювати "
                         f"`security_ceiling`={ceil} (отримано {smax}) — це одне й те саме "
                         f"обмеження, два різні числа роблять поведінку невизначеною")
    e.extend(validate_labels(cfg.get("labels"), bool(cfg.get("_labels_present"))))
    e.extend(validate_feeds(cfg.get("feeds")))
    dl = cfg.get("delivery")
    if not isinstance(dl, dict):
        e.append(f"`delivery`: мапа (отримано {dl!r})")
    else:
        tgt = str(dl.get("target") or "")
        tg_ok = (tgt.startswith("telegram:")
                 and re.fullmatch(r"-?\d+", tgt[len("telegram:"):].strip()) is not None)
        if not (tgt in DELIVERY_TARGETS or tg_ok):
            e.append(f"`delivery.target`: {' | '.join(DELIVERY_TARGETS)} або telegram:<числовий id> "
                     f"(id групи/супергрупи може бути від'ємним) "
                     f"(отримано {tgt!r}) — невідоме значення може відправити дайджест "
                     f"у чужий чат")
    e.extend(validate_quotas(quotas, cap))
    return e
