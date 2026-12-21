"""news_check_selguard.py — select() guards: cap<1, quota caps beyond cap, evicted never returns."""
from __future__ import annotations

from news_check_base import LABELS, sel
from news_check_util import _rc

# R12-1: select() itself rejects cap < 1 (not only validate/CLI)
for _r12_badcap in (0, -1):
    try:
        sel.select([_rc("y1", "yellow", "інше")],
                   {"cap": _r12_badcap, "security_ceiling": 1, "labels": LABELS})
        raise AssertionError(("select accepted cap", _r12_badcap))
    except ValueError as _e:
        assert "cap must be >= 1" in str(_e), str(_e)

# R12-2: quota max_slots/min_slots beyond cap do not create slots or a fake cap_all_red
_r12_over = sel.select(
    [_rc("r1", "red", "курс", ["fx"]), _rc("r2", "red", "інше", ["fx"]),
     _rc("y1", "yellow", "інше", ["fx"])],
    {"cap": 2, "security_ceiling": 2,
     "quotas": {"fx": {"min_slots": 3, "max_slots": 4}}, "labels": LABELS},
    {"clusters": 3, "articles": 3, "relevant": 3})
assert _r12_over["published"] == ["r1", "r2"] and _r12_over["counts"]["fx"] == 2, _r12_over
assert _r12_over["concession"] is None and _r12_over["concession_line"] is None, _r12_over

# R12-3: evicted id never returns to published (even with niche.max_slots > 1)
_r12_ev = sel.select(
    [{"id": "c0", "tier": "niche", "title": "x", "tags": "", "quota": []},
     {"id": "c1", "tier": "niche", "title": "x", "tags": "", "quota": ["security", "niche"]},
     {"id": "c2", "tier": "niche", "title": "x", "tags": "", "quota": ["fx", "security"]}],
    {"cap": 2, "security_ceiling": 2,
     "quotas": {"fx": {"pattern": ["x"], "min_slots": 2, "max_slots": 2},
                "security": {"pattern": ["x"], "min_slots": 2, "max_slots": 2},
                "niche": {"pattern": ["x"], "min_slots": 0, "max_slots": 2,
                          "seen_key": "seen_issue_ids"}},
     "labels": LABELS})
assert not (set(_r12_ev["evicted"]) & set(_r12_ev["published"])), _r12_ev
assert _r12_ev["evicted"] == ["c1"] and _r12_ev["published"] == ["c0", "c2"], _r12_ev
