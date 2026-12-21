"""news_check_r14d.py — finish lifecycle helpers + digest.py exit-code forwarding."""
from __future__ import annotations

import datetime as _rdt
import json
import os
import tempfile
from pathlib import Path as _R14Path

import finish_life as _r14_finmod
from news_check_base import HAS_YAML
from news_check_util import _r13_home, _r13_run

with tempfile.TemporaryDirectory() as _td:
    _h = _R14Path(_td)
    os.makedirs(_h / "cache")
    open(_h / "cache" / "input_2030-06-01.json", "w", encoding="utf-8").write(
        json.dumps({"generated_at": "2030-06-01T00:00:00+00:00"}))

    class _R14FakeDT(_r14_finmod.datetime):
        @classmethod
        def now(cls, tz=None):
            base = _r14_finmod.datetime(2030, 6, 1, 12, 0, 0)
            return base.replace(tzinfo=_rdt.timezone.utc) if tz else base

    _real_dt = _r14_finmod.datetime
    _r14_finmod.datetime = _R14FakeDT
    try:
        assert _r14_finmod.stale_reason(_h, "2030-06-01", 12, "blogwatcher") == "", \
            "age == freshness_hours must be fresh"
    finally:
        _r14_finmod.datetime = _real_dt
    assert _r14_finmod.stale_reason(_h, "2030-06-01", 12, "none") == "", \
        "adapter none must skip freshness"
    assert _r14_finmod.stale_reason(_h, "2030-06-02", 12, "blogwatcher",
                                    date_explicit=False) == "", \
        "default date without input must not be stale"
    assert _r14_finmod.stale_reason(_h, "2030-06-02", 12, "blogwatcher",
                                    date_explicit=True) != ""
    _h2 = _R14Path(_td) / "roll"
    os.makedirs(_h2 / "cache")
    open(_h2 / "cache" / "input_2026-01-01.json", "w", encoding="utf-8").write(
        json.dumps({"generated_at": "2026-01-01T23:55:00+00:00"}))
    assert _r14_finmod.resolve_day(_h2, None, "2026-01-02", "digest", "blogwatcher") == "2026-01-01"
    open(_h2 / "cache" / "2026-01-01.md", "w", encoding="utf-8").write("- old\n")
    assert _r14_finmod.resolve_day(_h2, None, "2026-01-02", "digest", "blogwatcher") == "2026-01-02"
    assert _r14_finmod.resolve_day(_h2, None, "2026-01-02", "digest", "none") == "2026-01-02"
    assert _r14_finmod.resolve_day(_h2, "2026-01-05", "2026-01-02", "digest",
                                   "blogwatcher") == "2026-01-05"

# G14-6: digest.py forwards non-zero exit codes and handles unknown subcommands
with tempfile.TemporaryDirectory() as _td:
    _r = _r13_run("digest.py", ["bogus"], home=_td)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr and \
        "підкоманда".encode() in _r.stderr, (_r.returncode, _r.stderr)
    _hbad = _r13_home(_td, "digest_sel_bad",
                      "version: 1\ncap: 0\nsources:\n  adapter: none\n", profiles=False)
    _in = os.path.join(_td, "dig_sel.json")
    json.dump({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}]},
              open(_in, "w", encoding="utf-8"), ensure_ascii=False)
    _r = _r13_run("digest.py", ["select", "--input", _in, "--config",
                                os.path.join(_hbad, "config.yaml")], home=_hbad)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
    _fx = _r13_home(_td, "digest_fin_stale", "version: 1\nsources:\n  adapter: none\n")
    open(os.path.join(_fx, "digest.md"), "w", encoding="utf-8").write("- item\n")
    open(os.path.join(_fx, "cache", f"{_rdt.date.today().isoformat()}.json"), "w",
         encoding="utf-8").write(json.dumps({
             "generated_at": (_rdt.datetime.now(_rdt.timezone.utc)
                              - _rdt.timedelta(hours=13)).isoformat(timespec="seconds"),
             "articles": []}))
    # adapter none is not stale — but finish still writes archive and returns 0
    _r = _r13_run("digest.py", ["finish", "--file", os.path.join(_fx, "digest.md")], home=_fx)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _r = _r13_run("digest.py", ["finish", "--file", os.path.join(_td, "nope.md")], home=_fx)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)

# R15-1: strict validate() messages for non-equivalent mutants (message-level oracle)
import copy as _r14_copy  # noqa: E402

import news_config as _ncfg  # noqa: E402


def _r15_cfg(*pairs):
    c = _r14_copy.deepcopy(_ncfg.defaults_from_example())
    for path, val in pairs:
        cur = c
        parts = path.split(".")
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = _r14_copy.deepcopy(val)
    return c


for _r15_name, _r15_c, _r15_msg in (
    ("N02_ceiling_zero_allowed",
     _r15_cfg(("security_ceiling", 0), ("quotas.security.max_slots", 0)),
     "`security_ceiling`: ціле ≥ 1 (отримано 0)"),
    ("N03_ceiling_gt_cap_allowed",
     _r15_cfg(("cap", 2), ("security_ceiling", 4), ("quotas.security.max_slots", 4)),
     "`security_ceiling`: ≤ cap=2, бо стеля не може перевищувати бюджет (отримано 4)"),
    ("N19_quota_niche_min_loose",
     _r15_cfg(("quotas.niche", {"pattern": ["реліз"], "min_slots": 2, "max_slots": 1,
                                "seen_key": "seen_issue_ids"})),
     "`quotas.niche.min_slots`: 0 або 1 (отримано 2)"),
    ("N22_quota_min_gt_cap_dropped",
     _r15_cfg(("quotas.fx", {"pattern": ["курс"], "min_slots": 16, "max_slots": 16})),
     "`quotas.fx.min_slots`: ≤ cap=15 (отримано 16)"),
):
    _r15_errs = _ncfg.validate(_r15_c)
    assert any(_r15_msg in m for m in _r15_errs), (_r15_name, _r15_msg, _r15_errs)

if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        _r15_cli = [
            ({"security_ceiling": 0, "quotas": {"security": {"max_slots": 0}}},
             "`security_ceiling`: ціле ≥ 1 (отримано 0)"),
            ({"cap": 2, "security_ceiling": 4, "quotas": {"security": {"max_slots": 4}}},
             "`security_ceiling`: ≤ cap=2, бо стеля не може перевищувати бюджет (отримано 4)"),
            ({"quotas": {"niche": {"pattern": ["реліз"], "min_slots": 2, "max_slots": 1,
                                   "seen_key": "seen_issue_ids"}}},
             "`quotas.niche.min_slots`: 0 або 1 (отримано 2)"),
            ({"quotas": {"fx": {"pattern": ["курс"], "min_slots": 16, "max_slots": 16}}},
             "`quotas.fx.min_slots`: ≤ cap=15 (отримано 16)"),
        ]
        for _i, (_raw, _msg) in enumerate(_r15_cli):
            _h = _r13_home(_td, f"r15bad{_i}", json.dumps(_raw), profiles=False)
            _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
            assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (
                _raw, _r.returncode, _r.stderr[-300:])
            assert _msg.encode() in _r.stderr, (_raw, _msg, _r.stderr[-400:])
