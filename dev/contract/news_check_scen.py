"""news_check_scen.py — canonical scenarios A–D, metamorphic sweep, regressions."""
from __future__ import annotations

import sys

from news_check_base import (ART, CAP, CEIL, CANONICAL, FOOTER_FORMULA, I, LABELS,
                             LINE_CUT, LINE_FX, _cands, plan, sel, weakest_of)
from news_sim_lib import quota_match

A_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu",
           "js", "estonia", "credit45", "uforce", "burnout", "pope", "crypto", "gemini", "starship"]
B_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu", "oleina", "oil",
           "trade", "storm",
           "js", "estonia", "uforce", "burnout", "ai_base", "nvidia", "pope", "crypto",
           "gemini", "starship"]
C_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu", "storm", "trade",
           "aid8",
           "js", "uforce", "burnout", "pope", "crypto", "gemini"]
D_order = ["border", "estonia", "credit45"]

Y_ART = ART
AP = plan(CAP - 1, A_order, CEIL)
BP = plan(CAP, B_order, CEIL)
CP = plan(CAP, C_order, CEIL)
DP = plan(2, D_order, CEIL)
assert "credit45" in DP["picks"], ("арбітр не спрацював: FX не взяв слот", DP["picks"])
assert "estonia" not in DP["picks"], ("безпека витіснила FX, хоч арбітр FX > security", DP["picks"])
assert DP["line"] == LINE_FX, ("рядок 2 футера не виставлено після поступки безпеки", DP["line"])

# R16-1: direct select() contract for security_ceiling=0 (config/validate require >= 1)
_z0_cands = [
    {"id": "r1", "tier": "red", "title": "", "tags": "", "quota": ["security"]},
    {"id": "r2", "tier": "red", "title": "", "tags": "", "quota": []},
    {"id": "y1", "tier": "yellow", "title": "", "tags": "", "quota": []},
    {"id": "y2", "tier": "yellow", "title": "", "tags": "", "quota": ["security"]},
]
_z0_cfg = {"cap": 3, "security_ceiling": 0, "labels": LABELS}
_z0_cnt = {"clusters": 4, "articles": 4, "relevant": 4}
try:
    _z0 = sel.select(_z0_cands, _z0_cfg, _z0_cnt)
except ValueError as _e:
    assert False, f"select(security_ceiling=0) мусить прийматися (0 = жодного security-🔴): {_e}"
assert _z0["cut"] == ["r1"], _z0
assert _z0["published"] == ["r2", "y1"] and _z0["picks"] == ["y1"], _z0
assert _z0["concession"] == {"key": "quota_cluster_cut", "reason_key": "ceiling_reason"}, _z0["concession"]
try:
    sel.select(_z0_cands, dict(_z0_cfg, security_ceiling=-1), _z0_cnt)
    raise AssertionError("select accepted security_ceiling=-1")
except ValueError as _e:
    assert "security_ceiling >= 0" in str(_e), str(_e)

# metamorphic check: same input under different cap/ceiling must move X/line
META = [(CAP, CEIL), (max(CAP // 2, 1), CEIL), (max(CAP // 3, 1), max(CEIL // 3, 0)), (CAP, 0)]
sigs = {}
for c, cl in dict.fromkeys(META):
    sigs[(c, cl)] = tuple((r["X"], r["line"]) for r in
                          (plan(max(c - 1, 1), A_order, cl), plan(c, B_order, cl),
                           plan(c, C_order, cl)))
if len(set(sigs.values())) < 2:
    print("МЕТАМОРФІКА: cap/ceiling не змінюють X/line — числа зашиті, а не параметри", file=sys.stderr)
    for k, v in sigs.items():
        print(f"  cap={k[0]} ceiling={k[1]}: {v}", file=sys.stderr)
    sys.exit(1)
assert all(x <= c for (c, _), sig in sigs.items() for x, _ in sig), "X перевищив cap"

# self-checks (eviction order)
assert weakest_of(["uforce", "burnout", "ai_base"], ["uforce", "burnout", "ai_base"]) == "ai_base"
assert weakest_of(["burnout", "ai_base"], ["burnout", "ai_base"]) == "ai_base"
assert weakest_of(["credit45", "js"], ["js", "credit45"]) == "credit45"
assert weakest_of(["gemini", "crypto"], ["crypto", "gemini"]) == "gemini"
assert weakest_of(["estonia", "uforce"], ["estonia", "uforce"]) == "uforce"
assert weakest_of(["uforce", "estonia"], ["estonia", "uforce"]) == "uforce"
assert weakest_of(["gemini", "pope"], ["gemini", "pope"]) == "gemini"

# pattern matching: title + tags, case-insensitive, section/source not considered
_FX_PAT = ["курс", "євро", "долар", "тариф", "податок", "зарплат", "грн"]
assert quota_match("Брюссель хоче надати Україні 45 млрд грн кредиту", "", _FX_PAT)
assert quota_match("Рада ухвалила рішення", "новий ТАРИФ на газ", _FX_PAT)
assert quota_match("Новий ТАРИФ", "", _FX_PAT)
assert not quota_match("Компанія запустила реліз", "деталі на сайті", _FX_PAT)
assert quota_match(I["credit45"]["headline"], "", _FX_PAT)
assert not quota_match(I["pope"]["headline"], "", _FX_PAT)
assert quota_match.__code__.co_varnames[:3] == ("title", "tags", "pattern")
assert "summary" not in quota_match.__code__.co_varnames[:3]
assert "summary" not in I["credit45"]["raw"]
assert not quota_match("Рада ухвалила рішення", "", _FX_PAT)

# core quota evicts ordinary yellow before niche (quota-vs-quota yields)
_order_mix = ["border", "kerch", "js", "uforce", "credit45"]
_r = plan(4, _order_mix, CEIL)
assert set(_r["picks"]) == {"js", "credit45"}, ("FX мав виселити uforce, а не niche js", _r["picks"])
assert _r["evicted"] == ["uforce"], ("жертвою FX мав стати uforce", _r["evicted"])

# two free non-red slots, two quotas — both must fit
for _ord in (["border", "credit45", "uforce", "estonia"],
             ["border", "uforce", "estonia", "credit45"],
             ["border", "uforce", "credit45", "estonia"]):
    _r = plan(3, _ord, CEIL)
    assert set(_r["picks"]) == {"credit45", "estonia"}, (_ord, _r["picks"])
    assert _r["evicted"] == ["uforce"], (_ord, _r["evicted"])
    assert _r["line"] is None, (_ord, _r["line"])

# FX ceiling: at most max_slots FX clusters in the final digest
_fx_order = ["border", "aid8", "credit45", "fx_rates", "uforce", "langchain", "gemini"]
_fx = plan(6, _fx_order, CEIL)
assert sum(1 for i in _fx["reds"] + _fx["picks"] if I[i]["fx"]) == 2, _fx["picks"]
assert "fx_rates" not in _fx["picks"]
assert "gemini" in _fx["picks"]
assert _fx["line"] is None
_fx1 = plan(3, ["aid8", "credit45", "uforce"], CEIL, fx_max=1)
assert sum(1 for i in _fx1["reds"] + _fx1["picks"] if I[i]["fx"]) == 1
assert "credit45" not in _fx1["picks"] and _fx1["line"] is None

assert all(sum(1 for i in s["reds"] + s["picks"] if I[i]["sec"]) <= CEIL for s in (AP, BP, CP))
if CANONICAL:
    assert (AP["X"], len(AP["cut"]), AP["evicted_js"]) == (14, 0, ["js"])
    assert AP["line"] is None
    assert any(I[i]["fx"] for i in AP["picks"])
    _cut_ceil = LINE_CUT.format(reason=f"стеля безпеки ≤{CEIL}")
    _cut_guard = LINE_CUT.format(reason="cap-guard")
    assert (BP["X"], len(BP["cut"])) == (15, 4) and BP["line"] == _cut_ceil
    assert (CP["X"], len(CP["cut"]), CP["evicted"]) == (15, 1, [])
    assert CP["evicted_js"] == [] and CP["js_skipped"] == ["js"] and CP["line"] == _cut_guard
    assert [sum(1 for i in s["reds"] + s["picks"] if I[i]["sec"]) for s in (AP, BP, CP)] == [3, 3, 3]
    assert BP["picks"] == ["js", "uforce"]
    assert "estonia" not in BP["picks"]
if CANONICAL:
    assert AP["concession"] is None
    assert BP["concession"] == {"key": "quota_cluster_cut", "reason_key": "ceiling_reason"}
    assert CP["concession"] == {"key": "quota_cluster_cut", "reason_key": "cap-guard"}
    assert DP["concession"] == {"key": "fx_took_last_slot"}
for _r, _k in ((AP, len(A_order)), (BP, len(B_order)), (CP, len(C_order)), (DP, len(D_order))):
    assert _r["formula"] == FOOTER_FORMULA.format(X=_r["X"], K=_k, Y=ART, Z=_k, Z_minus_X=_k - _r["X"])
    assert _r["Z"] == _k and _r["X"] <= _r["Z"] <= _k <= ART
