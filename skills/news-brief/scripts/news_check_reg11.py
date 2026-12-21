"""news_check_reg11.py — counts validation, Z<K, victim order, pattern strip, quota names."""
from __future__ import annotations

import json

from news_check_base import FOOTER_FORMULA, LABELS, sel
from news_check_util import _cli_slots, _rc, _reg, _reg_cfg
from news_sim_lib import quota_match
import prep as _prep

# counts: None or mapping; ints >= 0; X <= Z <= K <= Y → ValueError / CLI exit 2
_r11_cands2 = [_rc("r1", "red"), _rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше")]
for _r11_badcnt in ([1, 2], "abc", 5, True, {"clusters": -1}, {"clusters": "3"},
                    {"clusters": 3, "articles": 12, "relevant": 1},
                    {"clusters": 2, "articles": 1},
                    {"clusters": 2, "articles": 10, "relevant": 4}):
    try:
        sel.select(_r11_cands2, _reg_cfg(cap=2, ceiling=1, fx_max=1), _r11_badcnt)
        raise AssertionError(("counts accepted", _r11_badcnt))
    except ValueError:
        pass
for _r11_cnt in ([1, 2], "abc", 5, True, {"clusters": -1}, {"clusters": "3"},
                 {"clusters": 2, "articles": 1}):
    _r11_pc = _cli_slots({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}],
                          "counts": _r11_cnt})
    assert _r11_pc.returncode == 2 and "Traceback" not in _r11_pc.stderr, (
        _r11_cnt, _r11_pc.returncode, _r11_pc.stderr)

# Z < K → Z_minus_X = Z − X (not K − X) in footer and formula
_r11_zk_cands = [_rc(f"y{i}", "yellow", "інше") for i in range(5)]
_r11_zk_cfg = _reg_cfg(cap=2, ceiling=2, fx_max=2)
_r11_zk_cnt = {"clusters": 5, "articles": 12, "relevant": 3}
_r11_zk = sel.select(_r11_zk_cands, _r11_zk_cfg, _r11_zk_cnt)
assert _r11_zk["footer"] == {
    "X": 2, "K": 5, "Y": 12, "Z": 3, "Z_minus_X": 1,
    "formula": FOOTER_FORMULA.format(X=2, K=5, Y=12, Z=3, Z_minus_X=1)}, _r11_zk
_r11_zk_cli = _cli_slots({
    "config": {"cap": 2, "security_ceiling": 2, "quotas": _r11_zk_cfg["quotas"],
               "labels": LABELS},
    "candidates": _r11_zk_cands, "counts": _r11_zk_cnt})
assert _r11_zk_cli.returncode == 0, _r11_zk_cli.stderr
assert json.loads(_r11_zk_cli.stdout)["footer"] == _r11_zk["footer"]

# security victim — ordinary (y1) before niche-only (n1)
_r11_g7 = _reg([_rc("y1", "yellow", "інше"), _rc("n1", "niche", "реліз"),
                _rc("s1", "yellow", "обстріл"), _rc("s2", "yellow", "обстріл")],
               _reg_cfg(cap=3, ceiling=2, fx_max=2, sec_min=2,
                        niche={"pattern": ["реліз"], "min_slots": 0, "max_slots": 1}))
assert _r11_g7["evicted"] == ["y1"] and _r11_g7["published"] == ["n1", "s1", "s2"], _r11_g7

# `.strip()` quota patterns — " курс " matches, blank elements do not
assert quota_match("Курс долара", "", [" курс "])
assert quota_match("Курс долара", "", ["", "  ", " КУРС "])
assert not quota_match("Курс долара", "", ["   "]) and not quota_match("Курс долара", "", [""])
_r11_cfg8 = _prep.defaults_from_example()
_r11_cfg8["quotas"]["fx"]["pattern"] = [" курс "]
assert _prep.validate(_r11_cfg8) == [], _prep.validate(_r11_cfg8)
_r11_g8 = sel.select([_rc("y1", "yellow", "Курс долара"), _rc("y2", "yellow", "інше")],
                     _r11_cfg8, {"clusters": 2, "articles": 2, "relevant": 2})
assert _r11_g8["counts"]["fx"] == 1 and _r11_g8["published"] == ["y1", "y2"], _r11_g8

# explicit `quota` — known names only; unknown/case/space → exit 2
for _r11_q in (["bogus"], ["fx "], ["FX"], ["fx", "bogus"]):
    _r11_pq = _cli_slots({"candidates": [{"id": "a", "tier": "yellow", "title": "інше",
                                          "quota": _r11_q}]})
    assert _r11_pq.returncode == 2 and "Traceback" not in _r11_pq.stderr, (
        _r11_q, _r11_pq.returncode, _r11_pq.stderr)
    try:
        sel.select([_rc("a", "yellow", "інше", _r11_q)],
                   _reg_cfg(cap=2, ceiling=2, fx_max=2))
        raise AssertionError(("unknown quota accepted", _r11_q))
    except ValueError:
        pass
assert sel._flags({"id": "a", "tier": "yellow", "quota": ["fx", "bogus"]}, {}) == {"fx"}
