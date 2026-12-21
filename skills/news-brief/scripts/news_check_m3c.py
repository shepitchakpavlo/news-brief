"""news_check_m3c.py — round-M3 contract: finish_life edges, niche seed, schemas, X41."""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import finish_life as fl
import news_config as ncfg
from news_check_base import LABELS, _cands, sel
from news_check_util import SCRIPTS, _rc, _reg_cfg
from reader_env import env_map

# L02: invalid freshness_hours is rejected by stale_reason
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    _cache = _home / "cache"
    _cache.mkdir()
    _day = "2026-12-21"
    _gen = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    (_cache / f"input_{_day}.json").write_text(
        json.dumps({"generated_at": _gen, "articles": []}), encoding="utf-8")
    _why = fl.stale_reason(_home, _day, 0)
    assert "невалідний" in _why, _why

# L03: future input cannot be the latest input day
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    _cache = _home / "cache"
    _cache.mkdir()
    for _d in ("2026-12-20", "2030-01-05"):
        (_cache / f"input_{_d}.json").write_text("{}", encoding="utf-8")
    _day = fl.latest_input_day(_home, "2026-12-21")
    assert _day == "2026-12-20", _day

# L04: adapter none never rolls over to an unconsumed yesterday input
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    _cache = _home / "cache"
    _cache.mkdir()
    (_cache / "input_2026-12-20.json").write_text("{}", encoding="utf-8")
    _day = fl.resolve_day(_home, None, "2026-12-21", "digest", adapter="none")
    assert _day == "2026-12-21", _day

# N03: optional quotas.niche without max_slots seeds max_slots=1
_cfg = ncfg.resolve_config({"version": 1, "sources": {"adapter": "none"},
                            "quotas": {"niche": {"pattern": ["реліз"]}}})
assert _cfg["quotas"]["niche"]["max_slots"] == 1, _cfg["quotas"]["niche"]
assert not ncfg.validate(_cfg), ncfg.validate(_cfg)

# J04/J07/J08: actual accepted inputs/outputs conform to the shipped JSON schemas
_ASSETS = os.path.join(os.path.dirname(SCRIPTS), "assets")
_sin = json.load(open(os.path.join(_ASSETS, "slots-input.schema.json"), encoding="utf-8"))
_sout = json.load(open(os.path.join(_ASSETS, "slots-output.schema.json"), encoding="utf-8"))


def _serr(val, sch, path="$"):
    errs = []
    _t = sch.get("type")
    if _t is not None:
        _types = _t if isinstance(_t, list) else [_t]
        _ok = {"object": lambda x: isinstance(x, dict),
               "array": lambda x: isinstance(x, list),
               "string": lambda x: isinstance(x, str),
               "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
               "null": lambda x: x is None}
        if not any(_ok.get(_tp, lambda x: True)(val) for _tp in _types):
            return [f"{path}: want {_types} got {type(val).__name__}"]
    if "enum" in sch and val not in sch["enum"]:
        errs.append(f"{path}: {val!r} not in {sch['enum']}")
    if isinstance(val, str) and len(val) < sch.get("minLength", 0):
        errs.append(f"{path}: minLength")
    if (isinstance(val, (int, float)) and not isinstance(val, bool)
            and "minimum" in sch and val < sch["minimum"]):
        errs.append(f"{path}: minimum {sch['minimum']} got {val}")
    if isinstance(val, list):
        if sch.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in val}) != len(val):
            errs.append(f"{path}: uniqueItems")
        if sch.get("items"):
            for _i, _x in enumerate(val):
                errs += _serr(_x, sch["items"], f"{path}[{_i}]")
    if isinstance(val, dict):
        for _req in sch.get("required", []):
            if _req not in val:
                errs.append(f"{path}: missing {_req}")
        for _k, _sub in (sch.get("properties") or {}).items():
            if _k in val:
                errs += _serr(val[_k], _sub, f"{path}.{_k}")
    return errs


_in_payload = {"candidates": [], "counts": {"clusters": 0, "articles": 0, "relevant": 0}}
assert _serr(_in_payload, _sin) == [], ("input schema drift", _serr(_in_payload, _sin))
_out_empty = sel.select([], {"cap": 2, "security_ceiling": 1, "labels": LABELS},
                        {"clusters": 0, "articles": 0, "relevant": 0})
_out_cut = sel.select([_rc("r1", "red", "курс"), _rc("r2", "red", "курс")],
                      _reg_cfg(cap=1, ceiling=1, fx_max=1),
                      {"clusters": 2, "articles": 2, "relevant": 2})
_pcfg = {"cap": 2, "security_ceiling": 3, "labels": LABELS,
         "quotas": {"fx": {"max_slots": 2, "min_slots": 1},
                    "security": {"max_slots": 3, "min_slots": 1},
                    "niche": {"max_slots": 1, "min_slots": 0}}}
_out_fx = sel.select(_cands(["border", "estonia", "credit45"]), _pcfg,
                     {"clusters": 3, "articles": 32, "relevant": 3})
_out_cap = sel.select([_rc("r1", "red", "обстріл"), _rc("y1", "yellow", "курс")],
                      _reg_cfg(cap=1, ceiling=1, fx_max=1),
                      {"clusters": 2, "articles": 2, "relevant": 2})
_outs = [_out_empty, _out_cut, _out_fx, _out_cap]
_keys = {r["concession"]["key"] for r in _outs if r["concession"]}
assert _keys == {"quota_cluster_cut", "fx_took_last_slot", "cap_all_red"}, _keys
for _r in _outs:
    _se = _serr(_r, _sout)
    assert _se == [], ("output schema drift", _r.get("concession"), _se)

# X41: digest.py keeps its own safe_stdio for usage output with closed stderr + ascii
with tempfile.TemporaryDirectory():
    _env = env_map()
    _env["PYTHONIOENCODING"] = "ascii"
    _r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "digest.py"), "bogus"],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        preexec_fn=lambda: os.close(2), env=_env, timeout=60)
    assert _r.returncode == 2, (_r.returncode, _r.stdout[:120])
    assert _r.stdout.startswith(b"digest: "), _r.stdout[:200]
    assert b"UnicodeEncodeError" not in _r.stdout
