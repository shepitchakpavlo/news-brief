"""news_check_m3c.py — round-M3 contract: finish_life edges, niche seed, schemas, X41."""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import finish_life as fl
import news_config as ncfg
from news_check_util import SCRIPTS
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

# J04/J07/J08: schema-vs-code drift for counts minimum, concession keys, footer type
_ASSETS = os.path.join(os.path.dirname(SCRIPTS), "assets")
_sin = json.load(open(os.path.join(_ASSETS, "slots-input.schema.json"), encoding="utf-8"))
_sout = json.load(open(os.path.join(_ASSETS, "slots-output.schema.json"), encoding="utf-8"))
assert _sin["properties"]["counts"]["properties"]["articles"]["minimum"] == 0, \
    _sin["properties"]["counts"]["properties"]["articles"]
_sel_src = open(os.path.join(SCRIPTS, "slots_select.py"), encoding="utf-8").read()
_code_keys = set(re.findall(r'"key":\s*"([a-z_]+)"', _sel_src))
_enum = set(_sout["properties"]["concession"]["properties"]["key"]["enum"])
assert _enum == _code_keys == {"quota_cluster_cut", "fx_took_last_slot", "cap_all_red"}, (
    _enum, _code_keys)
assert _sout["properties"]["footer"]["properties"]["formula"]["type"] == "string", \
    _sout["properties"]["footer"]["properties"]["formula"]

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
