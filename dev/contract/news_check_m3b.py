"""news_check_m3b.py — round-M3 contract: feeds sync/list/wanted/tracked, reader_bin."""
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

import feeds as feeds_mod  # noqa: F401  (selftest surface)
import feeds_core as fc
import reader_bin as rb
from news_check_util import SCRIPTS, _r13_home, _r13_run
from reader_env import env_map


def _stub(path, log):
    open(path, "w", encoding="utf-8").write(
        "#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + log + "\nexit 0\n")
    os.chmod(path, 0o755)
    return path


def _db(path, rows=()):
    con = sqlite3.connect(path)
    con.executescript(
        "CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT, url TEXT, feed_url TEXT);")
    con.executemany("INSERT INTO blogs (name, url, feed_url) VALUES (?, ?, ?)", rows)
    con.commit()
    con.close()


def _auto(home, cfg):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        fc.auto_sync(home, cfg)


def _cfgw(stub=None, db=None, feeds=None, auto=None, adapter="blogwatcher"):
    src = {"adapter": adapter}
    if stub:
        src["bw_bin"] = stub
    src["bw_db"] = db or "/nonexistent-m3.db"
    f = {"feeds": feeds if feeds is not None else [{"name": "A", "url": "https://a/feed"}]}
    if auto is not None:
        f["auto_sync"] = auto
    return {"_adapter_explicit": True, "sources": src, "feeds": f}


# F04: --home overrides NEWS_DIGEST_HOME (broken env home must not matter)
with tempfile.TemporaryDirectory() as _td:
    _good = _r13_home(_td, "good", json.dumps({"version": 1, "sources": {"adapter": "none"}}),
                      profiles=False)
    _bad = _r13_home(_td, "bad", "version: [unclosed\n", profiles=False)
    _r = _r13_run("feeds.py", ["list", "--home", _good], home=_bad)
    assert _r.returncode == 0 and b"0/0" in _r.stdout, (_r.returncode, _r.stderr)

# F05: list mark/summary strip trailing slash
with tempfile.TemporaryDirectory() as _td:
    _dbp = os.path.join(_td, "f05.db")
    _db(_dbp, [("A", "https://a/feed", "")])
    _h = _r13_home(_td, "f05", json.dumps({
        "version": 1, "sources": {"adapter": "none", "bw_db": _dbp},
        "feeds": {"feeds": [{"name": "A", "url": "https://a/feed/"}]}}), profiles=False)
    _r = _r13_run("feeds.py", ["list"], home=_h)
    assert _r.returncode == 0 and "✓".encode() in _r.stdout and b"1/1" in _r.stdout, (
        _r.returncode, _r.stdout, _r.stderr)

# C01/C02: wanted rejects string list; name falls back to url
assert fc.wanted({"feeds": {"feeds": "https://x/feed"}}) == []
assert fc.wanted({"feeds": {"feeds": [{"url": "https://a/feed"}]}})[0]["name"] == "https://a/feed"

# C03/C04: tracked normalizes slashes and records feed_url
with tempfile.TemporaryDirectory() as _td:
    _dbp = os.path.join(_td, "c03.db")
    _db(_dbp, [("B", "https://a/feed/", ""), ("C", "https://site/", "https://site/feed")])
    _t = fc.tracked(Path(_dbp))
    assert "https://a/feed" in _t, _t
    assert "https://site/feed" in _t, _t

# C05: missing DB is silent
_tv = io.StringIO()
with contextlib.redirect_stderr(_tv):
    _d = fc.tracked(Path("/nonexistent-m3-dir/no.db"))
assert _d == {} and _tv.getvalue() == "", _tv.getvalue()

# C07: sync without --apply never calls the reader
with tempfile.TemporaryDirectory() as _td:
    _log = os.path.join(_td, "add.log")
    _stub_p = _stub(os.path.join(_td, "bw"), _log)
    _buf = io.StringIO()
    with contextlib.redirect_stdout(_buf), contextlib.redirect_stderr(_buf):
        _rc = fc.sync(Path(_td), _cfgw(_stub_p, os.path.join(_td, "none.db")), apply=False)
    assert _rc == 0 and "план" in _buf.getvalue(), (_rc, _buf.getvalue())
    assert not os.path.exists(_log), "sync без --apply викликав reader"

# C08: adapter none sync exits 0 with a message
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf), contextlib.redirect_stderr(_buf):
    _rc = fc.sync(Path("/nonexistent-m3"), _cfgw(adapter="none"), apply=False)
assert _rc == 0 and "не blogwatcher" in _buf.getvalue(), (_rc, _buf.getvalue())

# C09: add OSError does not stop remaining feeds
with tempfile.TemporaryDirectory() as _td:
    _badbin = os.path.join(_td, "badbw")
    open(_badbin, "w", encoding="utf-8").write("#!/nonexistent/interp\n")
    os.chmod(_badbin, 0o755)
    _cfg = _cfgw(_badbin, os.path.join(_td, "none.db"), feeds=[
        {"name": "A", "url": "https://a/feed"}, {"name": "B", "url": "https://b/feed"}])
    _buf = io.StringIO()
    with contextlib.redirect_stdout(_buf), contextlib.redirect_stderr(_buf):
        _rc = fc.sync(Path(_td), _cfg, apply=True)
    assert _rc == 1 and "додано 0 з 2" in _buf.getvalue(), (_rc, _buf.getvalue())

# C10: auto_sync:false writes nothing and never calls the reader
with tempfile.TemporaryDirectory() as _td:
    _log = os.path.join(_td, "add.log")
    _stub_p = _stub(os.path.join(_td, "bw"), _log)
    _homep = Path(_td)
    _auto(_homep, _cfgw(_stub_p, os.path.join(_td, "none.db"), auto=False))
    assert not (_homep / "cache" / fc.STATE).exists() and not os.path.exists(_log)

# C11: unchanged fingerprint skips the second sync
with tempfile.TemporaryDirectory() as _td:
    _log = os.path.join(_td, "add.log")
    _stub_p = _stub(os.path.join(_td, "bw"), _log)
    _homep = Path(_td)
    (_homep / "interests.md").write_text("- тема\n", encoding="utf-8")
    _cfg = _cfgw(_stub_p, os.path.join(_td, "none.db"))
    _auto(_homep, _cfg)
    _auto(_homep, _cfg)
    _lines = open(_log, encoding="utf-8").read().splitlines() if os.path.exists(_log) else []
    assert len(_lines) == 1, _lines
    assert (_homep / "cache" / fc.STATE).exists()

# C12/C13: empty feeds and adapter none write no state
with tempfile.TemporaryDirectory() as _td:
    _homep = Path(_td)
    _auto(_homep, _cfgw(feeds=[]))
    assert not (_homep / "cache" / fc.STATE).exists(), "empty feeds wrote state"
    _auto(_homep, _cfgw(adapter="none"))
    assert not (_homep / "cache" / fc.STATE).exists(), "adapter none wrote state"

# R01/R03/R04/R05: reader_bin real PATH lookup by requested name + validation
with tempfile.TemporaryDirectory() as _td:
    _bin = os.path.join(_td, "bin")
    os.makedirs(_bin)
    _real = _stub(os.path.join(_bin, "blogwatcher-cli"), os.path.join(_td, "l"))
    _other = _stub(os.path.join(_bin, "other-cli"), os.path.join(_td, "l"))
    _code = ("import sys, reader_bin as rb; "
             "print(rb.resolve_reader_bin(sys.argv[1]) or '')")

    def _which(arg):
        _p = subprocess.run([sys.executable, "-c", _code, arg], cwd=SCRIPTS,
                            env=dict(env_map(), PATH=_bin), capture_output=True, text=True)
        assert _p.returncode == 0, (arg, _p.stderr)
        return _p.stdout.strip()

    assert _which("") == str(Path(_real).resolve())
    assert _which("blogwatcher-cli") == str(Path(_real).resolve())
    assert _which("other-cli") == str(Path(_other).resolve())
    assert _which("missing-cli-m4") == ""
    _dir = os.path.join(_td, "adir")
    os.makedirs(_dir)
    assert rb.resolve_reader_bin(_dir) is None, rb.resolve_reader_bin(_dir)
    _link = os.path.join(_td, "linkbw")
    os.symlink(_real, _link)
    _got = rb.resolve_reader_bin(_link)
    assert _got == Path(_real).resolve() and str(_got) != str(Path(_link).expanduser()), (
        _got, _link)
