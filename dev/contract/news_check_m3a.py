"""news_check_m3a.py — round-M3 contract: prep preflight, scan/sync, warnings, input."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

import news_config as _ncfg
import prep_input
from news_check_util import _jout, _r13_home, _r13_run
from reader_env import env_map

_DAY = "2026-12-21"


def _home(td, name, cfg):
    h = os.path.join(td, name)
    os.makedirs(os.path.join(h, "cache"))
    open(os.path.join(h, "config.yaml"), "w", encoding="utf-8").write(cfg)
    return h


def _mkdb(db):
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT, url TEXT, feed_url TEXT);"
        "CREATE TABLE articles (id INTEGER PRIMARY KEY, blog_id INTEGER, title TEXT, url TEXT,"
        " published_date TEXT, categories TEXT, is_read INTEGER);")
    con.commit()
    con.close()


def _stub(path, log, rc=0):
    open(path, "w", encoding="utf-8").write(
        "#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + log + f"\nexit {rc}\n")
    os.chmod(path, 0o755)
    return path


# P02: prep without config.yaml → exit 2 and the init hint (not silent success)
with tempfile.TemporaryDirectory() as _td:
    _h = os.path.join(_td, "empty")
    _r = _r13_run("prep.py", ["--no-scan"], home=_h)
    assert _r.returncode == 2 and "потрібен init".encode() in _r.stderr, (_r.returncode, _r.stderr)

    # P08 + S05: --force-defaults works without config, including implicit adapter
    os.makedirs(os.path.join(_td, "empty2"))
    _r = _r13_run("prep.py", ["--force-defaults", "--print-config"],
                  home=os.path.join(_td, "empty2"), env_extra={"PATH": "/usr/bin:/bin"})
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _d = _jout(_r.stdout)
    assert _d["cap"] == 15 and "sources" in _d, _r.stdout[:200]

# P05 + P06: implicit adapter still reads the configured DB; service keys never in payload
with tempfile.TemporaryDirectory() as _td:
    _db = os.path.join(_td, "bw.db")
    _mkdb(_db)
    _con = sqlite3.connect(_db)
    _con.executescript(
        "INSERT INTO blogs VALUES (1,'B','https://b/feed','');"
        "INSERT INTO articles VALUES (1,1,'t','https://a/1','2026-12-20',NULL,0);")
    _con.commit()
    _con.close()
    _h = _home(_td, "p06", json.dumps({
        "version": 1, "sources": {"bw_db": _db, "bw_bin": "/nonexistent-bw-x"}}))
    _r = _r13_run("prep.py", ["--no-scan", "--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _p = json.load(open(os.path.join(_h, "cache", f"input_{_DAY}.json"), encoding="utf-8"))
    assert len(_p["articles"]) == 1 and _p["articles"][0]["id"] == 1, _p["articles"]
    assert not [k for k in _p["config"] if k.startswith("_")], sorted(_p["config"])

# S01/S03/S04: auto-sync + scan consent gate + scan failure warning
with tempfile.TemporaryDirectory() as _td:
    _bin = os.path.join(_td, "bin")
    os.makedirs(_bin)
    _log = os.path.join(_td, "bw.log")
    _stub(os.path.join(_bin, "bw"), _log)
    _db = os.path.join(_td, "s01.db")
    _mkdb(_db)
    _cfg = json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": os.path.join(_bin, "bw"), "bw_db": _db},
        "feeds": {"feeds": [{"name": "A", "url": "https://a/feed"}]}})
    _h = _home(_td, "s01", _cfg)
    _r = _r13_run("prep.py", ["--no-scan", "--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert not os.path.exists(os.path.join(_h, "cache", "feeds_state.json")), "S03: sync under --no-scan"
    assert not os.path.exists(_log), open(_log, encoding="utf-8").read()
    _h = _home(_td, "s01b", _cfg)
    _r = _r13_run("prep.py", ["--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert os.path.exists(os.path.join(_h, "cache", "feeds_state.json")), "S01: auto_sync skipped"
    _logtxt = open(_log, encoding="utf-8").read()
    assert " add " in _logtxt and " scan" in _logtxt, _logtxt

with tempfile.TemporaryDirectory() as _td:
    _bin = os.path.join(_td, "bin")
    os.makedirs(_bin)
    _log = os.path.join(_td, "bw.log")
    _stub(os.path.join(_bin, "blogwatcher-cli"), _log)
    _db = os.path.join(_td, "s02.db")
    _mkdb(_db)
    _h = _home(_td, "s02", json.dumps({"version": 1, "sources": {"bw_db": _db}}))
    _r = _r13_run("prep.py", ["--date", _DAY], home=_h,
                  env_extra={"PATH": _bin + os.pathsep + env_map().get("PATH", "")})
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert "scan: пропущено".encode() in _r.stdout, _r.stdout
    assert not os.path.exists(_log), open(_log, encoding="utf-8").read()

with tempfile.TemporaryDirectory() as _td:
    _bin = os.path.join(_td, "bin")
    os.makedirs(_bin)
    _log = os.path.join(_td, "bw.log")
    _stub(os.path.join(_bin, "bw"), _log, rc=1)
    _db = os.path.join(_td, "s04.db")
    _mkdb(_db)
    _h = _home(_td, "s04", json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": os.path.join(_bin, "bw"), "bw_db": _db}}))
    _r = _r13_run("prep.py", ["--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert "scan завершився з кодом 1".encode() in _r.stderr, _r.stderr

# W01/W03/W04: no legacy note even when older files sit outside the data dir; language warnings fire
with tempfile.TemporaryDirectory() as _td:
    _fake = os.path.join(_td, "fakehome")
    os.makedirs(os.path.join(_fake, ".hermes"))
    open(os.path.join(_fake, ".hermes", "news-interests.md"), "w", encoding="utf-8").write("- x\n")
    _h = os.path.join(_td, "explicit")
    os.makedirs(_h)
    _r = _r13_run("prep.py", ["--no-scan"], home=_h, env_extra={"HOME": _fake})
    assert _r.returncode == 2 and "потрібен init".encode() in _r.stderr, (_r.returncode, _r.stderr)
    assert "старий профіль".encode() not in _r.stderr, _r.stderr

with tempfile.TemporaryDirectory() as _td:
    _h = _home(_td, "w03", json.dumps({
        "version": 1, "language": "en", "sources": {"adapter": "none"},
        "labels": _ncfg.DEFAULTS["labels"]}))
    _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
    assert _r.returncode == 0 and "кирилицю".encode() in _r.stderr, (_r.returncode, _r.stderr)
    _h = _home(_td, "w04", json.dumps({
        "version": 1, "language": "en", "sources": {"adapter": "none"},
        "labels": {"no_items": "none"}}))
    _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
    assert _r.returncode == 0 and "labels без ключів".encode() in _r.stderr, (
        _r.returncode, _r.stderr)

# I03/I04/I06: fetch order, exclusive write_input, print-config explicit flag
with tempfile.TemporaryDirectory() as _td:
    _db = os.path.join(_td, "o.db")
    _mkdb(_db)
    _con = sqlite3.connect(_db)
    _con.executescript(
        "INSERT INTO blogs VALUES (1,'B','','');"
        "INSERT INTO articles VALUES (1,1,'a','u1','2026-12-19','',0);"
        "INSERT INTO articles VALUES (2,1,'b','u2','2026-12-20','',0);")
    _con.commit()
    _con.close()
    _rows = prep_input.fetch_unread(Path(_db))
    assert [x["id"] for x in _rows] == [2, 1], _rows
    _d = Path(_td)
    _p = prep_input.write_input(_d, _DAY, {"a": 1})
    try:
        prep_input.write_input(_d, _DAY, {"a": 2})
    except FileExistsError:
        pass
    else:
        raise AssertionError("write_input overwrote an existing input")
    assert json.loads(_p.read_text(encoding="utf-8"))["a"] == 1

    _h = _r13_home(_td, "i06", json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": __import__("sys").executable,
        "bw_db": os.path.join(_td, "x.db")}}), profiles=False)
    _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _d = _jout(_r.stdout)
    assert _d["_resolved"]["adapter_explicit"] is True, _d["_resolved"]
    assert "не задано".encode() not in _r.stderr, _r.stderr

# I07/I08: build_payload uses the passed interests/feedback arguments, not a re-read of home files
with tempfile.TemporaryDirectory() as _td:
    _pp = Path(_td)
    (_pp / "interests.md").write_text("- з файлу\n", encoding="utf-8")
    (_pp / "feedback.md").write_text("- з файлу\n", encoding="utf-8")
    _pl = prep_input.build_payload({"version": 1}, _pp, [], interests="- з аргументу\n",
                                   feedback="- з аргументу\n")
    assert _pl["interests"] == "- з аргументу\n" and _pl["feedback"] == "- з аргументу\n", _pl
    _pl2 = prep_input.build_payload({"version": 1}, _pp, [])
    assert _pl2["interests"] == "- з файлу\n" and _pl2["feedback"] == "- з файлу\n", _pl2
