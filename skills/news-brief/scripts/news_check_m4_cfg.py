"""news_check_m4_cfg.py — round-M4 contract: config/validation, defaults order, util paths/stdio."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import news_config as ncfg
import news_util
import prep_warn
from news_check_util import SCRIPTS
from news_defaults import DELIVERY_TARGETS
from news_validate_feed import validate_feeds
from reader_env import env_map


def _cfg():
    return json.loads(json.dumps(ncfg.DEFAULTS))


# G-M4-9: unknown nested key skipped with warning; missing labels wording
_buf = io.StringIO()
with contextlib.redirect_stderr(_buf):
    _rc = ncfg.resolve_config({"version": 1, "sources": {"adapter": "blogwatcher", "typo": 1}})
assert "typo" not in _rc["sources"], _rc["sources"]
assert "sources.typo" in _buf.getvalue() and "невідомий ключ" in _buf.getvalue(), _buf.getvalue()
_buf = io.StringIO()
with contextlib.redirect_stderr(_buf):
    _rc2 = ncfg.resolve_config({"version": 1, "language": "en", "sources": {"adapter": "none"}})
    prep_warn.language_warnings(_rc2)
_out = _buf.getvalue()
assert "`labels` не задано" in _out and "без ключів" not in _out, _out

# NC3: partial example YAML deep-updates the embedded defaults (keeps nested keys)
if ncfg.yaml is not None:
    with tempfile.TemporaryDirectory() as _td:
        _ex = Path(_td) / "example.yaml"
        _ex.write_text("version: 1\nsources:\n  bw_db: /tmp/from-example.db\n", encoding="utf-8")
        with mock.patch.object(ncfg, "EXAMPLE", _ex):
            _cfg_ex = ncfg.defaults_from_example()
        assert _cfg_ex["sources"] == {"adapter": "blogwatcher", "bw_bin": "",
                                      "bw_db": "/tmp/from-example.db"}, _cfg_ex["sources"]

# G-M4-18: delivery target order user-visible; feeds string produces exactly one error
assert DELIVERY_TARGETS == ("local", "origin", "bot-chat"), DELIVERY_TARGETS
_c = _cfg()
_c["delivery"]["target"] = "bogus"
_errs = ncfg.validate(_c)
assert any("local | origin | bot-chat" in e for e in _errs), _errs
_fe = validate_feeds({"feeds": "x"})
assert len(_fe) == 1 and "рядок" in _fe[0], _fe

# G-M4-11: fx/security min_slots 0 rejected; blank niche.seen_key rejected
_c = _cfg()
_c["quotas"]["fx"]["min_slots"] = 0
_errs = ncfg.validate(_c)
assert any("quotas.fx.min_slots" in e for e in _errs), _errs
_c = _cfg()
_c["quotas"]["niche"] = {"pattern": ["реліз"], "min_slots": 0, "max_slots": 1,
                         "seen_key": "  "}
_errs = ncfg.validate(_c)
assert any("seen_key" in e for e in _errs), _errs

# G-M4-10: telegram:<negative id> accepted; ceiling=cap+1 rejected; partial < / > rejected
_c = _cfg()
_c["delivery"]["target"] = "telegram:-1001234567890"
assert ncfg.validate(_c) == [], ncfg.validate(_c)
_c = _cfg()
_c["security_ceiling"] = _c["cap"] + 1
_c["quotas"]["security"]["max_slots"] = _c["security_ceiling"]
_errs = ncfg.validate(_c)
assert any("security_ceiling" in e and "≤ cap" in e for e in _errs), _errs
for _secs in (["<a"], ["a>"]):
    _c = _cfg()
    _c["sections"] = _secs
    _errs = ncfg.validate(_c)
    assert any("sections" in e and "плейсхолдер" in e for e in _errs), (_secs, _errs)

# G-M4-12: relative sqlite path resolves; ASCII strict stderr survives safe_stdio
# (backslashreplace keeps \uXXXX escapes on both streams)
with tempfile.TemporaryDirectory() as _td:
    _db = Path(_td) / "rel.db"
    _con = sqlite3.connect(_db)
    _con.execute("CREATE TABLE t (x INTEGER)")
    _con.commit()
    _con.close()
    _old = os.getcwd()
    os.chdir(_td)
    try:
        try:
            _con = news_util.sqlite_ro(Path("rel.db"))
            try:
                _row = _con.execute("SELECT COUNT(*) FROM t").fetchone()
            finally:
                _con.close()
        except Exception as _e:
            raise AssertionError(("sqlite_ro relative path failed",
                                  type(_e).__name__, str(_e))) from None
    finally:
        os.chdir(_old)
    assert _row == (0,), _row
_py = (
    "import io, os, sys, news_util\n"
    "buf = io.BytesIO()\n"
    "sys.stderr = io.TextIOWrapper(buf, encoding='ascii', errors='strict')\n"
    "news_util.safe_stdio()\n"
    "print('привіт', file=sys.stderr)\n"
    "sys.stderr.flush()\n"
    "os.write(1, buf.getvalue())\n")
_r = subprocess.run([sys.executable, "-c", _py], cwd=SCRIPTS, env=env_map(),
                    capture_output=True)
assert _r.returncode == 0, (_r.returncode, _r.stdout[:300], _r.stderr[:300])
assert b"\\u043f" in _r.stdout, _r.stdout[:300]
