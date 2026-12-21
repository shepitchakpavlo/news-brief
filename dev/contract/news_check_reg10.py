"""news_check_reg10.py — round-10 regressions + slots CLI config/placeholder tests."""
from __future__ import annotations

import json

from news_check_base import HAS_YAML, LABELS, sel
from news_check_util import _cli_slots, _rc, _reg, _reg_cfg, _reg_cfg as _cfg
import prep

# R10-5: security short via niche.max_slots is not an fx_took_last_slot concession
_ncfg = _reg_cfg(cap=2, ceiling=2, fx_max=1, fx_min=1, sec_min=2,
                 niche={"pattern": ["реліз"], "max_slots": 1, "min_slots": 0})
_g6 = _reg([_rc("y1", "yellow", "курс"), _rc("y2", "yellow", "обстріл реліз"),
            _rc("y3", "yellow", "обстріл реліз")], _ncfg)
assert _g6["published"] == ["y1", "y2"] and _g6["counts"] == {"fx": 1, "security": 1, "niche": 1}, _g6
assert _g6["concession"] is None and _g6["concession_line"] is None, _g6

# R10-4: partial counts cascade K=len, Y=K, Z=K
_fc = _reg([_rc(f"y{i}", "yellow", "інше") for i in range(5)],
           _reg_cfg(cap=2, ceiling=2, fx_max=2))
_fp = sel.select([_rc(f"y{i}", "yellow", "інше") for i in range(5)],
                 _reg_cfg(cap=2, ceiling=2, fx_max=2), {"clusters": 3})
assert _fp["footer"]["X"] == 2 and _fp["footer"]["K"] == 3 and _fp["footer"]["Y"] == 3 \
    and _fp["footer"]["Z"] == 3 and _fp["footer"]["Z_minus_X"] == 1, _fp

# R10-3: `quota` not a list → ValueError (CLI exit 2), not silent ignore
try:
    sel.select([_rc("a", "yellow", "інше", "fx")], _reg_cfg(cap=2, ceiling=2, fx_max=2))
    raise AssertionError("quota string accepted")
except ValueError as _e:
    assert "quota" in str(_e)

_min_payload = {"candidates": [
    {"id": "r1", "tier": "red", "title": "Обстріл енергетики", "tags": ""},
    {"id": "r2", "tier": "red", "title": "Інша новина", "tags": ""},
    {"id": "y1", "tier": "yellow", "title": "Інша новина 2", "tags": ""},
    {"id": "y2", "tier": "yellow", "title": "Курс долара: тариф грн", "tags": ""},
], "counts": {"clusters": 4, "articles": 4, "relevant": 4}}
_min = _cli_slots(_min_payload, "version: 1\ncap: 3\n")
if HAS_YAML:
    assert _min.returncode == 0, _min.stderr
    _mout = json.loads(_min.stdout)
    assert _mout["published"] == ["r1", "r2", "y2"], _mout
    assert (_mout["footer"].get("formula")
            and _mout["counts"] == {"fx": 1, "security": 1, "niche": 0}), _mout
else:
    assert _min.returncode == 2 and "Traceback" not in _min.stderr, (
        _min.returncode, _min.stderr)

# (5) broken labels.footer.* placeholders: validate() catches, slots.py → exit 2
_badcfg = prep.defaults_from_example()
_badcfg["labels"]["footer"]["formula"] = "picked {X} of {K} (dropped {Z-X})"
assert any("labels.footer.formula" in x for x in prep.validate(_badcfg)), prep.validate(_badcfg)
_badcfg2 = prep.defaults_from_example()
_badcfg2["labels"]["footer"]["quota_cluster_cut"] = "cut ({oops})"
assert any("labels.footer.quota_cluster_cut" in x for x in prep.validate(_badcfg2))
_badp = _cli_slots({"config": {"cap": 2, "security_ceiling": 1, "quotas": {},
                              "labels": {"footer": {"formula": "picked {X} of {K} (dropped {Z-X})"}}},
                     "candidates": [{"id": "a", "tier": "yellow"}]})
assert _badp.returncode == 2 and "Traceback" not in _badp.stderr, (_badp.returncode, _badp.stderr)
_badm = _cli_slots({"candidates": [{"id": "a", "tier": "yellow"}]},
                   "version: 1\ncap: 4\nlabels:\n  footer:\n    formula: \"picked {X} of {K} (dropped {Z-X})\"\n")
assert _badm.returncode == 2 and "Traceback" not in _badm.stderr, (_badm.returncode, _badm.stderr)

# (5b) embedded `config` in candidates JSON resolves like --config
_emb = _cli_slots({"config": {"version": 1, "cap": 3, "security_ceiling": 3},
                   "candidates": _min_payload["candidates"], "counts": _min_payload["counts"]})
assert _emb.returncode == 0, _emb.stderr
_eout = json.loads(_emb.stdout)
assert _eout["published"] == ["r1", "r2", "y2"], _eout
assert _eout["counts"] == {"fx": 1, "security": 1, "niche": 0}, _eout
assert _eout["footer"].get("formula"), _eout
_emb_bad = _cli_slots({"config": {"version": 1, "cap": 2, "security_ceiling": 0},
                       "candidates": [{"id": "a", "tier": "red"}]})
assert _emb_bad.returncode == 2 and "Traceback" not in _emb_bad.stderr, (
    _emb_bad.returncode, _emb_bad.stderr)
_emb_nl = _cli_slots({"config": {"version": 1, "cap": 1, "security_ceiling": 1,
                                 "quotas": {"fx": {"pattern": ["курс"], "min_slots": 1, "max_slots": 1},
                                            "security": {"pattern": ["обстріл"], "min_slots": 1,
                                                         "max_slots": 1},
                                            "arbiter": "fx_over_security"}},
                      "candidates": [{"id": "r1", "tier": "red", "title": "Інша"},
                                     {"id": "y1", "tier": "yellow", "title": "Курс"}]})
assert _emb_nl.returncode == 0, _emb_nl.stderr
_nl = json.loads(_emb_nl.stdout)
assert _nl["concession"] is not None and _nl["concession_line"], _nl

# R10-1 CLI: neither --config nor embedded config → example defaults (quotas active)
_plain = {"candidates": [{"id": f"y{i}", "tier": "yellow", "title": "Інша новина", "tags": ""}
                         for i in range(15)]
          + [{"id": f"f{i}", "tier": "yellow", "title": "Курс долара: тариф", "tags": ""}
             for i in range(5)]}
_nc = _cli_slots(_plain)
assert _nc.returncode == 0, _nc.stderr
_no = json.loads(_nc.stdout)
assert _no["counts"]["fx"] == 1 and any(p.startswith("f") for p in _no["published"]), _no

# R10-3 CLI: `quota` as string → exit 2 without traceback
_qs = _cli_slots({"candidates": [{"id": "a", "tier": "yellow", "title": "інше", "quota": "fx"}]})
assert _qs.returncode == 2 and "Traceback" not in _qs.stderr, (_qs.returncode, _qs.stderr)
