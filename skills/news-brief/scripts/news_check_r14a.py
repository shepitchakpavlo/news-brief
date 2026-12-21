"""news_check_r14a.py — config validation contract (invalid values + CLI branches)."""
from __future__ import annotations

import copy
import json
import os
import tempfile

import news_config as _ncfg
from news_check_base import HAS_YAML
from news_check_util import _r13_home, _r13_run


def _r14_cfg(path, val):
    c = copy.deepcopy(_ncfg.defaults_from_example())
    cur = c
    parts = path.split(".")
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = val
    if path == "labels" and val is None:
        c["_labels_present"] = True
    return c


_r14_bad = [
    ("version", 2, "version"),
    ("cap", 0, "cap"), ("cap", "5", "cap"), ("cap", True, "cap"),
    ("security_ceiling", 0, "security_ceiling"), ("security_ceiling", 16, "security_ceiling"),
    ("freshness_hours", 0, "freshness_hours"), ("freshness_hours", -1, "freshness_hours"),
    ("freshness_hours", float("nan"), "freshness_hours"),
    ("freshness_hours", float("inf"), "freshness_hours"),
    ("freshness_hours", "12", "freshness_hours"), ("freshness_hours", True, "freshness_hours"),
    ("language", "", "language"), ("language", "   ", "language"), ("language", 5, "language"),
    ("sections", [], "sections"), ("sections", ["<topic>"], "sections"),
    ("sections", [" "], "sections"), ("sections", [1], "sections"),
    ("sources", [1], "sources"), ("sources.adapter", "rss", "sources.adapter"),
    ("sources.adapter", "bogus", "sources.adapter"), ("sources.adapter", None, "sources.adapter"),
    ("sources.bw_bin", 5, "sources.bw_bin"), ("sources.bw_db", "", "sources.bw_db"),
    ("quotas", [], "quotas"), ("quotas.arbiter", "bogus", "quotas.arbiter"),
    ("quotas.security", None, "quotas.security"),
    ("quotas.security.max_slots", 2, "quotas.security.max_slots"),
    ("quotas.niche", {"pattern": ["реліз"], "min_slots": 0, "max_slots": 2,
                      "seen_key": "seen_issue_ids"}, "quotas.niche.max_slots"),
    ("quotas.niche", {"pattern": [], "min_slots": 0, "max_slots": 1,
                      "seen_key": "seen_issue_ids"}, "quotas.niche.pattern"),
    ("quotas.niche", {"pattern": ["реліз"], "min_slots": 0, "max_slots": 1,
                      "seen_key": ""}, "quotas.niche.seen_key"),
    ("quotas.fx", {"pattern": ["курс"], "min_slots": 3, "max_slots": 2}, "quotas.fx"),
    ("quotas.fx", {"pattern": ["курс"], "min_slots": 1, "max_slots": 16},
     "quotas.fx.max_slots"),
    ("delivery", "local", "delivery"),
    ("delivery.target", "telegram:abc", "delivery.target"),
    ("delivery.target", "telegram:+123", "delivery.target"),
    ("delivery.target", "bogus", "delivery.target"),
    ("labels", None, "labels"),
    ("labels.no_items", "   ", "labels.no_items"), ("labels.no_items", 5, "labels.no_items"),
    ("labels.sections", "x", "labels.sections"),
    ("labels.sections.recheck", "", "labels.sections.recheck"),
    ("labels.footer", None, "labels.footer"),
    ("labels.footer.formula", "відібрано {X}", "labels.footer.formula"),
    ("labels.footer.quota_cluster_cut", "cut ({oops})", "labels.footer.quota_cluster_cut"),
    ("feeds", "yes", "feeds"), ("feeds.auto_sync", "true", "feeds.auto_sync"),
    ("feeds.auto_sync", 1, "feeds.auto_sync"),
    ("feeds.feeds", "https://a/feed", "feeds.feeds"),
    ("feeds.feeds", [{"name": "A"}], "feeds.feeds[0].url"),
    ("feeds.feeds", [{"url": "https://a"}], "feeds.feeds[0].name"),
    ("feeds.feeds", [{"name": "A", "url": "https://a", "topic": "<t>"}], "feeds.feeds[0].topic"),
    ("feeds.feeds", [{"name": "A", "url": "https://a", "topic": 5}], "feeds.feeds[0].topic"),
    ("feeds.feeds", ["str"], "feeds.feeds[0]"),
]
for _r14_p, _r14_v, _r14_tok in _r14_bad:
    _r14_errs = _ncfg.validate(_r14_cfg(_r14_p, _r14_v))
    assert _r14_errs and any(_r14_tok in m for m in _r14_errs), (
        _r14_p, _r14_v, _r14_errs)

_r14_cli_bad = [
    ({"version": 2}, "version"), ({"cap": 0}, "cap"),
    ({"security_ceiling": 0}, "security_ceiling"),
    ({"freshness_hours": 0}, "freshness_hours"),
    ({"freshness_hours": True}, "freshness_hours"),
    ({"language": ""}, "language"), ({"sections": []}, "sections"),
    ({"sections": ["<topic>"]}, "sections"),
    ({"sources": {"adapter": "rss"}}, "sources.adapter"),
    ({"sources": {"adapter": "bogus"}}, "sources.adapter"),
    ({"quotas": {"niche": {"pattern": ["x"], "min_slots": 0, "max_slots": 2,
                            "seen_key": "seen_issue_ids"}}}, "quotas.niche.max_slots"),
    ({"quotas": {"fx": {"min_slots": 3, "max_slots": 2}}}, "quotas.fx"),
    ({"quotas": {"fx": {"max_slots": 16}}}, "quotas.fx.max_slots"),
    ({"feeds": {"auto_sync": "true"}}, "feeds.auto_sync"),
    ({"delivery": {"target": "telegram:abc"}}, "delivery.target"),
    ({"labels": None}, "labels"),
    ({"labels": {"no_items": "   "}}, "labels.no_items"),
    ({"labels": {"footer": {"formula": "відібрано {X}"}}}, "labels.footer.formula"),
]
if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        for _i, (_raw, _tok) in enumerate(_r14_cli_bad):
            _h = _r13_home(_td, f"bad{_i}", json.dumps(_raw), profiles=False)
            _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
            assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (
                _raw, _r.returncode, _r.stderr[-300:])
            assert _tok.encode() in _r.stderr, (_raw, _tok, _r.stderr[-300:])
        # unknown top/nested keys are warnings (exit 0), not errors and never silent
        _hu = _r13_home(_td, "unknown_top", json.dumps(
            {"version": 1, "sources": {"adapter": "none"}, "bogus_top": 1}), profiles=False)
        _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_hu)
        assert _r.returncode == 0 and b"warning" in _r.stderr and b"bogus_top" in _r.stderr, (
            _r.returncode, _r.stderr)
        _hn = _r13_home(_td, "unknown_nested", json.dumps(
            {"version": 1, "sources": {"adapter": "none"},
             "quotas": {"fx": {"max_slot": 1}}}), profiles=False)
        _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_hn)
        assert _r.returncode == 0 and b"warning" in _r.stderr and b"quotas.fx.max_slot" in _r.stderr, (
            _r.returncode, _r.stderr)
