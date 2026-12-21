"""news_check_m4_prep.py — round-M4 contract: prep scan/DB/input/warnings/reader_bin."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shlex
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest import mock

import news_config as ncfg
import prep_input
import prep_warn
import reader_bin as rb
from news_check_util import _jout, _r13_home, _r13_run

_DAY = "2026-12-21"


def _mkdb(db, rows=()):
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT, url TEXT, feed_url TEXT);"
        "CREATE TABLE articles (id INTEGER PRIMARY KEY, blog_id INTEGER, title TEXT, url TEXT,"
        " published_date TEXT, categories TEXT, is_read INTEGER);")
    for title, url, pub, cats, read in rows:
        con.execute("INSERT INTO blogs (id, name, url, feed_url) VALUES (1, 'B', '', '')")
        con.execute("INSERT INTO articles (blog_id, title, url, published_date, categories, is_read)"
                    " VALUES (1, ?, ?, ?, ?, ?)", (title, url, pub, cats, read))
    con.commit()
    con.close()


def _argv_stub(path, log):
    open(path, "w", encoding="utf-8").write(
        "#!/bin/sh\nfor a in \"$@\"; do printf '%s\\n' \"$a\" >> " + shlex.quote(log))
    open(path, "a", encoding="utf-8").write("; done\nexit 0\n")
    os.chmod(path, 0o755)
    return path


def _bad_stub(path):
    open(path, "w", encoding="utf-8").write("#!/nonexistent/interp-m4\n")
    os.chmod(path, 0o755)
    return path


# G-M4-1: scan argv contract, stable error line, OSError is caught (rc0, no traceback)
with tempfile.TemporaryDirectory() as _td:
    _log = os.path.join(_td, "argv.log")
    _bw = _argv_stub(os.path.join(_td, "bw"), _log)
    _db = os.path.join(_td, "ps1.db")
    _mkdb(_db)
    _cfg = json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": _bw, "bw_db": _db}, "feeds": {"feeds": []}})
    _h = _r13_home(_td, "ps1", _cfg, profiles=False)
    _r = _r13_run("prep.py", ["--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _got = [x for x in open(_log, encoding="utf-8").read().splitlines() if x]
    assert _got == ["--db", _db, "scan"], _got
    assert b"news-prep: scan: exit 0" in _r.stdout, _r.stdout

with tempfile.TemporaryDirectory() as _td:
    _bw = _bad_stub(os.path.join(_td, "badbw"))
    _db = os.path.join(_td, "ps3.db")
    _mkdb(_db)
    _cfg = json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": _bw, "bw_db": _db}, "feeds": {"feeds": []}})
    _h = _r13_home(_td, "ps3", _cfg, profiles=False)
    _r = _r13_run("prep.py", ["--date", _DAY], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert b"Traceback" not in _r.stderr, _r.stderr
    assert b"news-prep: scan: \xd0\xbf\xd0\xbe\xd0\xbc\xd0\xb8\xd0\xbb\xd0\xba\xd0\xb0 " in _r.stdout, _r.stdout

# G-M4-3: explicit blogwatcher with unreadable DB exits 1 (not 2)
with tempfile.TemporaryDirectory() as _td:
    _h = _r13_home(_td, "p5", json.dumps({"version": 1, "sources": {
        "adapter": "blogwatcher", "bw_bin": sys.executable,
        "bw_db": os.path.join(_td, "missing.db")}}), profiles=False)
    _r = _r13_run("prep.py", ["--no-scan", "--date", _DAY], home=_h)
    assert _r.returncode == 1, (_r.returncode, _r.stderr)
    assert "ПОМИЛКА читання БД".encode() in _r.stderr and b"Traceback" not in _r.stderr, _r.stderr

# G-M4-4: unreadable profile text is ""; article published[:10] and tags keep trailing space
assert prep_input.read_text(Path(tempfile.gettempdir())) == "", "unreadable read_text must be empty"
with tempfile.TemporaryDirectory() as _td:
    _db = os.path.join(_td, "pi.db")
    con = sqlite3.connect(_db)
    con.executescript(
        "CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT, url TEXT, feed_url TEXT);"
        "CREATE TABLE articles (id INTEGER PRIMARY KEY, blog_id INTEGER, title TEXT, url TEXT,"
        " published_date TEXT, categories TEXT, is_read INTEGER);"
        "INSERT INTO blogs VALUES (1, 'B', '', '');"
        "INSERT INTO articles VALUES (1, 1, 't1', 'https://a/1', '2026-12-20T09:30:00', 'tag1', 0);"
        "INSERT INTO articles VALUES (2, 1, 't2', 'https://a/2', NULL, NULL, 0);")
    con.commit()
    con.close()
    _rows = {a["url"]: a for a in prep_input.fetch_unread(Path(_db))}
    assert set(_rows) == {"https://a/1", "https://a/2"}, _rows
    _a1, _a2 = _rows["https://a/1"], _rows["https://a/2"]
    assert _a1["id"] == 1 and isinstance(_a1["id"], int), _a1
    assert _a1["published"] == "2026-12-20", _a1
    assert _a1["tags"] == "tag1 ", _a1
    assert _a2["published"] == "" and _a2["tags"] == "" and _a2["id"] == 2, _a2

# G-M4-5: --print-config _resolved.db_is_default true only for the default DB
with tempfile.TemporaryDirectory() as _td:
    _dbp = os.path.join(_td, "explicit.db")
    _h = _r13_home(_td, "pi3", json.dumps({"version": 1, "sources": {
        "adapter": "none", "bw_db": _dbp}}), profiles=False)
    _r = _r13_run("prep.py", ["--no-scan", "--print-config"], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _d = _jout(_r.stdout)
    assert _d["_resolved"]["db_is_default"] is False, _d["_resolved"]
    assert _d["_resolved"]["db"] == _dbp, _d["_resolved"]
    _e = os.path.join(_td, "empty")
    os.makedirs(_e)
    _r2 = _r13_run("prep.py", ["--force-defaults", "--print-config"], home=_e)
    assert _r2.returncode == 0, (_r2.returncode, _r2.stderr)
    _d2 = _jout(_r2.stdout)
    assert _d2["_resolved"]["db_is_default"] is True, _d2["_resolved"]

# G-M4-13: legacy_note no hits -> "", uk-UA silent, shadow warning requires both files
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td) / "news-digest"
    _home.mkdir()
    _legacy = Path(_td) / "legacy"
    _legacy.mkdir()
    with mock.patch.object(prep_warn, "DEFAULT_HOME", str(_home)), \
            mock.patch.object(prep_warn, "LEGACY_DIR", str(_legacy)):
        assert prep_warn.legacy_note(_home) == "", prep_warn.legacy_note(_home)
        (_legacy / "news-interests.md").write_text("- x\n", encoding="utf-8")
        assert "старий профіль" in prep_warn.legacy_note(_home)
    _buf = io.StringIO()
    with contextlib.redirect_stderr(_buf):
        prep_warn.language_warnings({"language": "uk-UA",
                                     "quotas": {"fx": {"pattern": ["курс"]}},
                                     "_labels_raw": ncfg.DEFAULTS["labels"]})
    assert _buf.getvalue() == "", _buf.getvalue()
    _own = Path(_td) / "own"
    _own.mkdir()
    (_own / "interests.md").write_text("- тема\n", encoding="utf-8")
    _old = Path(_td) / "old"
    _old.mkdir()
    with mock.patch.object(prep_warn, "DEFAULT_HOME", str(_own)), \
            mock.patch.object(prep_warn, "LEGACY_DIR", str(_old)):
        _buf = io.StringIO()
        with contextlib.redirect_stderr(_buf):
            _is_legacy = prep_warn.legacy_shadow_warnings(_own)
        assert _is_legacy is True and _buf.getvalue() == "", (_is_legacy, _buf.getvalue())

# G-M4-19: bw_bin strip; embedded NUL path -> None (ValueError caught)
with tempfile.TemporaryDirectory() as _td:
    _exe = os.path.join(_td, "bw")
    open(_exe, "w", encoding="utf-8").write("#!/bin/sh\n")
    os.chmod(_exe, 0o755)
    assert rb.resolve_reader_bin(f" {_exe} ") == Path(_exe).resolve()
    with mock.patch.object(rb.shutil, "which", side_effect=ValueError("bad lookup")):
        try:
            _got = rb.resolve_reader_bin("")
        except Exception as _e:
            raise AssertionError(("ValueError branch dropped", type(_e).__name__,
                                  str(_e))) from None
    assert _got is None, _got
