"""news_check_r14b.py — shared config resolution, feeds config validation, schema types."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path as _R14Path

import news_config as _ncfg
from news_check_base import HAS_YAML, sel
from news_check_util import _reg_cfg, _r13_home, _r13_run

# G14-8: defaults_from_example() really reads assets/config.example.yaml (injected example)
if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        _ex = os.path.join(_td, "example.yaml")
        open(_ex, "w", encoding="utf-8").write("version: 1\ncap: 7\n")
        _old_ex = _ncfg.EXAMPLE
        _ncfg.EXAMPLE = _R14Path(_ex)
        try:
            assert _ncfg.defaults_from_example()["cap"] == 7, "defaults_from_example must read EXAMPLE"
        finally:
            _ncfg.EXAMPLE = _old_ex

# G14-4: prep / slots / finish / feeds share ONE config resolution for the same file
if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        _cfg_null = os.path.join(_td, "cfgnull.yaml")
        open(_cfg_null, "w", encoding="utf-8").write("version: 1\nlabels: null\n")
        _hin = os.path.join(_td, "in.json")
        json.dump({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}],
                   "config": {"labels": None}},
                  open(_hin, "w", encoding="utf-8"), ensure_ascii=False)
        _h = _r13_home(_td, "eq_null", "version: 1\nlabels: null\n", profiles=False)
        assert _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h).returncode == 2
        assert _r13_run("slots.py", ["--input", _hin], home=_td).returncode == 2
        assert _r13_run("slots.py", ["--input", _hin, "--config", _cfg_null], home=_td).returncode == 2
        assert _r13_run("finish.py", ["--print-config"], home=_h).returncode == 2
        assert _r13_run("feeds.py", ["list"], home=_h).returncode == 2
        # mixed-case adapter normalized identically everywhere
        _h2 = _r13_home(_td, "eq_case", "version: 1\nsources:\n  adapter: BlogWatcher\n"
                                        "  bw_bin: %s\n" % json.dumps(sys.executable),
                        profiles=False)
        _hin2 = os.path.join(_td, "in2.json")
        json.dump({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}],
                   "config": {"sources": {"adapter": "BlogWatcher"}}},
                  open(_hin2, "w", encoding="utf-8"), ensure_ascii=False)
        _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h2)
        assert _r.returncode == 0, _r.stderr
        _r = _r13_run("slots.py", ["--input", _hin2], home=_td)
        assert _r.returncode == 0, _r.stderr
        _r = _r13_run("finish.py", ["--print-config"], home=_h2)
        assert _r.returncode == 0, _r.stderr
        assert _r13_run("feeds.py", ["list"], home=_h2).returncode == 0

# G14-3: feeds.py validates config (no traceback / no silent exit 0 on invalid values)
if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        for _i, _raw in enumerate((
                {"sources": [1]}, {"sources": {"adapter": "bogus"}},
                {"feeds": "https://a/feed"},
                {"feeds": {"feeds": [{"url": "https://a/feed"}]}})):
            _h = _r13_home(_td, f"fbad{_i}", json.dumps(_raw), profiles=False)
            for _cmd in ("list", "sync", "fingerprint"):
                _r = _r13_run("feeds.py", [_cmd], home=_h)
                assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (
                    _raw, _cmd, _r.returncode, _r.stderr[-300:])
        _hf = _r13_home(_td, "fbadfp", "version: 1\nsources:\n  adapter: none\n",
                        profiles=False)
        _ip = os.path.join(_hf, "interests.md")
        open(_ip, "w", encoding="utf-8").write("## Активні теми\n- тест\n")
        os.chmod(_ip, 0)
        try:
            _r = _r13_run("feeds.py", ["fingerprint"], home=_hf)
        finally:
            os.chmod(_ip, 0o600)
        assert _r.returncode == 2 and b"Traceback" not in _r.stderr and \
            "не читається".encode() in _r.stderr, (_r.returncode, _r.stderr)

# G14-5: schema types/minLength enforced by select() → ValueError / CLI exit 2
for _r14_badcand in (
        {"id": 1, "tier": "yellow"}, {"id": True, "tier": "yellow"},
        {"id": 1.5, "tier": "yellow"}, {"id": "", "tier": "yellow"},
        {"id": "   ", "tier": "yellow"},
        {"id": "a", "tier": "yellow", "title": ["x"]},
        {"id": "a", "tier": "yellow", "tags": 5},
        {"id": "a", "tier": "yellow", "section": 5}):
    try:
        sel.select([_r14_badcand], _reg_cfg(cap=2, ceiling=2, fx_max=2))
        raise AssertionError(("invalid candidate accepted", _r14_badcand))
    except ValueError:
        pass
for _r14_badlist in ([None], ["x"]):
    try:
        sel.select(_r14_badlist, _reg_cfg(cap=2, ceiling=2, fx_max=2))
        raise AssertionError(("invalid candidates accepted", _r14_badlist))
    except ValueError:
        pass
from news_check_util import _cli_slots  # noqa: E402

for _r14_badcand in ({"id": 1, "tier": "yellow"}, {"id": True, "tier": "yellow"},
                     {"id": 1.5, "tier": "yellow"},
                     {"id": "a", "tier": "yellow", "title": ["x"]}):
    _rb = _cli_slots({"candidates": [_r14_badcand]})
    assert _rb.returncode == 2 and "Traceback" not in _rb.stderr, (
        _r14_badcand, _rb.returncode, _rb.stderr)
for _r14_badlist in ([None], ["x"]):
    _rb = _cli_slots({"candidates": _r14_badlist})
    assert _rb.returncode == 2 and "Traceback" not in _rb.stderr, (
        _r14_badlist, _rb.returncode, _rb.stderr)
