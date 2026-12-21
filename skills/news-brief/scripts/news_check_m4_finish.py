"""news_check_m4_finish.py — round-M4 contract: finish archive naming/text, date/freshness, mark tails."""
from __future__ import annotations

import contextlib
import datetime as _dt
import io
import json
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from unittest import mock

import finish
import finish_life as fl
import finish_mark as fm
from news_check_util import _r13_run

_DAY = "2026-12-21"


def _input(home, day, when=None):
    cache = home / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    gen = (when or _dt.datetime.now(_dt.timezone.utc)).isoformat(timespec="seconds")
    (cache / f"input_{day}.json").write_text(
        json.dumps({"generated_at": gen, "articles": []}), encoding="utf-8")


# G-M4-7: archive collision names/full sequence and archive summary literal
class _FixedDT:
    @staticmethod
    def now():
        return _dt.datetime(2026, 12, 21, 13, 37, 42)


with tempfile.TemporaryDirectory() as _td:
    _arch = Path(_td) / "arch"
    _arch.mkdir()
    with mock.patch.object(finish, "datetime", _FixedDT):
        _p1 = finish._write_archive(_arch, _DAY, "one")
        _p2 = finish._write_archive(_arch, _DAY, "two")
        _p3 = finish._write_archive(_arch, _DAY, "three")
    assert _p1.name == f"{_DAY}.md", _p1.name
    assert _p2.name == f"{_DAY}-133742.md", _p2.name
    assert _p3.name == f"{_DAY}-133742-1.md", _p3.name
    assert [_p.read_text(encoding="utf-8") for _p in (_p1, _p2, _p3)] == ["one", "two", "three"]

with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td) / "home"
    _home.mkdir()
    (_home / "config.yaml").write_text("version: 1\nsources:\n  adapter: none\n", encoding="utf-8")
    _text = "- крапка\n"
    _r = _r13_run("finish.py", ["--stdin"], home=str(_home), input_bytes=_text.encode("utf-8"))
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _out = _r.stdout.decode("utf-8")
    assert re.search(r"^архів: .+ \(\d+ симв\.\)$", _out, re.M), _out

# G-M4-8: today's input is the newest; consumed partial-date archive blocks rollover
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    for _d in ("2026-12-19", "2026-12-20", "2026-12-21"):
        _input(_home, _d)
    assert fl.latest_input_day(_home, "2026-12-21") == "2026-12-21"
    assert fl.latest_input_day(_home, "2026-12-20") == "2026-12-20"
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    (_home / "cache").mkdir()
    (_home / "cache" / "input_2026-12-20.json").write_text("{}", encoding="utf-8")
    (_home / "cache" / "2026-12-20-120000.md").write_text("x", encoding="utf-8")
    assert fl.resolve_day(_home, None, "2026-12-21", "digest", "blogwatcher") == "2026-12-21"

# G-M4-17: missing-input message lists 3 other inputs; hours=None -> invalid, not TypeError
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    for _d in ("2026-12-18", "2026-12-19", "2026-12-20"):
        _input(_home, _d)
    _msg = fl.stale_reason(_home, "2026-12-21", 12, "blogwatcher", date_explicit=True)
    for _n in ("input_2026-12-18.json", "input_2026-12-19.json", "input_2026-12-20.json"):
        assert _n in _msg, (_n, _msg)
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    _input(_home, _DAY)
    try:
        _why = fl.stale_reason(_home, _DAY, None)
    except Exception as _e:
        raise AssertionError(("stale_reason raised", type(_e).__name__, str(_e))) from None
    assert "невалідний" in _why, _why

# FM6: failed per-id read error line reports the LAST stderr line
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td) / "home"
    _cache = _home / "cache"
    _cache.mkdir(parents=True)
    (_cache / f"input_{_DAY}.json").write_text(json.dumps(
        {"articles": [{"id": 1, "url": "https://a/1"}]}), encoding="utf-8")
    _db = Path(_td) / "m.db"
    _con = sqlite3.connect(_db)
    _con.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY, is_read INTEGER)")
    _con.execute("INSERT INTO articles VALUES (1, 0)")
    _con.commit()
    _con.close()
    _stub = Path(_td) / "bw"
    _stub.write_text("#!/bin/sh\nprintf 'line1\\nline2\\n' >&2\nexit 1\n", encoding="utf-8")
    os.chmod(_stub, 0o755)
    _obuf, _ebuf = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(_obuf), contextlib.redirect_stderr(_ebuf):
        _rc = fm.mark(_home, _DAY, "- [x](https://a/1)\n", {"adapter": "blogwatcher"},
                      True, _stub, _db)
    assert _rc == 1, (_rc, _obuf.getvalue(), _ebuf.getvalue())
    assert "· line2" in _ebuf.getvalue(), _ebuf.getvalue()
