"""news_check_cli.py — slots.py CLI contract, niche/pattern quotas, round-8 regressions."""
from __future__ import annotations

import json

from news_check_base import (ART, CAP, CEIL, CANONICAL, FOOTER_FORMULA, I, LABELS,
                             _cands, plan, sel)
from news_check_scen import A_order, AP
from news_check_util import _cli_slots, _rc, _reg, _reg_cfg, _run_slots

_pcap = max(CAP - 1, 1)
_pceil = min(CEIL, _pcap)
_cfg = {"cap": _pcap, "security_ceiling": _pceil,
        "quotas": {"fx": {"max_slots": min(2, _pcap), "min_slots": 1},
                   "security": {"max_slots": _pceil, "min_slots": 1}},
        "labels": LABELS}
_p = _run_slots({"config": _cfg, "candidates": _cands(A_order),
                 "counts": {"clusters": len(A_order), "articles": ART, "relevant": len(A_order)}})
assert _p.returncode == 0, _p.stderr
_out = json.loads(_p.stdout)
assert _out["published"] == AP["reds"] + AP["picks"] and _out["footer"]["X"] == AP["X"]
assert _out["concession"] == AP["concession"]
assert _out["concession_line"] == AP["line"]
assert _out["footer"]["Z_minus_X"] == len(A_order) - AP["X"]
assert _out["counts"]["security"] <= CEIL and _out["counts"]["fx"] <= 2
_bad = _run_slots({"candidates": [{"id": "x", "tier": "bogus"}]})
assert _bad.returncode == 2 and "Traceback" not in _bad.stderr, (_bad.returncode, _bad.stderr)

# niche: one item per run (max_slots 1) — the higher-ranked niche candidate wins
_nc = {"cap": 4, "security_ceiling": 3, "quotas": {"niche": {"max_slots": 1}},
       "labels": LABELS}
_n = sel.select([{"id": "a", "tier": "niche"}, {"id": "b", "tier": "niche"},
                 {"id": "y1", "tier": "yellow"}, {"id": "y2", "tier": "yellow"}], _nc)
assert _n["published"] == ["a", "y1", "y2"] and _n["counts"]["niche"] == 1, _n

# pattern-driven quotas (no explicit `quota`): title + tags decide membership in slots.py
_pc = {"cap": 4, "security_ceiling": 1,
       "quotas": {"fx": {"pattern": ["грн"], "min_slots": 1, "max_slots": 2},
                  "security": {"pattern": ["обстріл"], "min_slots": 1, "max_slots": 1}},
       "labels": LABELS}
_pd = sel.select([
    {"id": "r1", "tier": "red", "title": "Обстріл енергетики", "tags": ""},
    {"id": "r2", "tier": "red", "title": "Обстріл порту", "tags": ""},
    {"id": "y1", "tier": "yellow", "title": "Курс: 45 млрд грн", "tags": ""},
    {"id": "y2", "tier": "yellow", "title": "Інше", "tags": "тариф грн"},
], _pc)
assert _pd["counts"]["security"] == 1, _pd
assert _pd["counts"]["fx"] == 2 and _pd["published"][-2:] == ["y1", "y2"], _pd
assert _pd["concession"] == {"key": "quota_cluster_cut", "reason_key": "ceiling_reason"}, _pd

# (1) candidate in several quotas: a guarantee never breaks another hard cap nor revives evicted
_g1 = _reg([_rc("r1", "red", "обстріл"), _rc("y1", "yellow", "інше"),
            _rc("y2", "yellow", "курс обстріл")], _reg_cfg(cap=3, ceiling=1, fx_max=2))
assert _g1["counts"]["security"] <= 1 and _g1["published"] == ["r1", "y1"], _g1
_g2 = _reg([_rc("r1", "red", "курс"), _rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше2"),
            _rc("s1", "yellow", "обстріл курс")], _reg_cfg(cap=3, ceiling=2, fx_max=1))
assert _g2["counts"]["fx"] <= 1 and _g2["counts"]["security"] <= 2, _g2
_g3 = _reg([_rc("c0", "yellow", "обстріл"), _rc("c1", "niche", "реліз", ["fx", "niche"])],
           _reg_cfg(cap=1, ceiling=1, fx_max=1, niche={"max_slots": 1, "min_slots": 0}))
assert _g3["counts"]["fx"] == 1 and _g3["published"] == ["c1"] and _g3["evicted"] == ["c0"], _g3
assert not (set(_g3["evicted"]) & set(_g3["published"])), _g3
_g4 = _reg([_rc("y1", "yellow", "інше"), _rc("n1", "niche", "реліз"),
            _rc("n2", "niche", "реліз", ["fx"])],
           _reg_cfg(cap=2, ceiling=2, fx_max=2, niche={"pattern": ["реліз"], "max_slots": 1, "min_slots": 0}))
assert _g4["counts"]["niche"] <= 1, _g4

# (2) niche is the 🟡+ level: red with niche pattern is not a niche item
_g5 = _reg([_rc("r1", "red", "major update"), _rc("r2", "red", "release notes"),
            _rc("y1", "yellow", "інше")],
           _reg_cfg(cap=3, niche={"pattern": ["major", "release", "реліз"], "max_slots": 1, "min_slots": 0}))
assert _g5["counts"]["niche"] == 0 and _g5["reds"] == ["r1", "r2"], _g5

# (3) min_slots > 1 for fx/security and niche.min_slots=1
_m1 = _reg([_rc("r1", "red"), _rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше2"),
            _rc("f1", "yellow", "курс"), _rc("f2", "yellow", "курс")],
           _reg_cfg(cap=3, fx_min=2, fx_max=3))
assert _m1["counts"]["fx"] == 2 and set(_m1["picks"]) == {"f1", "f2"}, _m1
_m2 = _reg([_rc("r1", "red", "обстріл"), _rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше2"),
            _rc("s1", "yellow", "обстріл")], _reg_cfg(cap=3, sec_min=2))
assert _m2["counts"]["security"] == 2, _m2
_m3 = _reg([_rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше2"), _rc("n1", "niche", "реліз")],
           _reg_cfg(cap=2, ceiling=2, fx_max=2,
                    niche={"pattern": ["реліз"], "max_slots": 1, "min_slots": 1}))
assert "n1" in _m3["published"] and _m3["counts"]["niche"] == 1, _m3
