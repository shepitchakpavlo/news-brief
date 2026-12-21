"""news_check_m2.py — round-M2 contract: finish edges, config edges, digest constants."""
from __future__ import annotations

import datetime as _m2dt
import json
import os
import sqlite3
import tempfile

import digest as _m2dg
from news_check_base import HAS_YAML
from news_check_util import _r13_home, _r13_run
from reader_env import env_map as _m2_env

_TD = _m2dt.date.today().isoformat()
_YD = (_m2dt.date.today() - _m2dt.timedelta(days=1)).isoformat()
_GEN = _m2dt.datetime.now(_m2dt.timezone.utc).isoformat(timespec="seconds")
_ART = [{"id": 1, "url": "uX"}]

# contract constants of the single lifecycle owner (no bulk read-all)
assert _m2dg.LIFECYCLE == ("prep", "select", "DELIVER", "finish:archive+read-by-id",
                           "STATE:cache/state.json"), _m2dg.LIFECYCLE
assert "read-all" not in json.dumps(_m2dg.EXIT_CODES), _m2dg.EXIT_CODES


def _m2_home(td, name, cfg="version: 1\nsources:\n  adapter: none\n"):
    return _r13_home(td, name, cfg, profiles=False)


def _m2_in(h, day, gen=None):
    open(os.path.join(h, "cache", f"input_{day}.json"), "w", encoding="utf-8").write(
        json.dumps({"generated_at": gen or _GEN, "articles": _ART}, ensure_ascii=False))


def _m2_md(td, text="- item uX\n"):
    p = os.path.join(td, "brief_m2.md")
    open(p, "w", encoding="utf-8").write(text)
    return p


# G-M2-1: finish.py without config.yaml keeps the default adapter read-only (no marking)
with tempfile.TemporaryDirectory() as _td:
    _h = os.path.join(_td, "home")
    os.makedirs(os.path.join(_h, "cache"))
    _home = os.path.join(_td, "user")
    _db = os.path.join(_home, ".blogwatcher-cli", "blogwatcher-cli.db")
    os.makedirs(os.path.dirname(_db))
    _con = sqlite3.connect(_db)
    _con.executescript("CREATE TABLE articles (id INTEGER PRIMARY KEY, url TEXT, is_read INTEGER);"
                       "INSERT INTO articles VALUES (1,'uX',0);")
    _con.commit()
    _con.close()
    _bin = os.path.join(_td, "bin")
    os.makedirs(_bin)
    _log = os.path.join(_td, "bw.log")
    _bw = os.path.join(_bin, "blogwatcher-cli")
    open(_bw, "w", encoding="utf-8").write(
        "#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + _log + "\nexit 0\n")
    os.chmod(_bw, 0o755)
    _m2_in(_h, _TD)
    _r = _r13_run("finish.py", ["--file", _m2_md(_td)], home=_h,
                  env_extra={"HOME": _home, "PATH": _bin + os.pathsep + _m2_env().get("PATH", "")})
    assert _r.returncode == 0 and "не задано явно".encode() in _r.stderr, (_r.returncode, _r.stderr)
    assert not os.path.exists(_log), open(_log, encoding="utf-8").read()
    _con = sqlite3.connect(_db)
    assert _con.execute("SELECT is_read FROM articles WHERE id=1").fetchone()[0] == 0
    _con.close()

# G-M2-2: finish.py edges — whitespace-only brief, naive generated_at, explicit --date,
# --mode topic never rolls over to an unconsumed yesterday input
if HAS_YAML:
    _BWCFG = ("version: 1\nsources:\n  adapter: blogwatcher\n  bw_bin: %s\n  bw_db: %s\n")
    with tempfile.TemporaryDirectory() as _td:
        _h = _m2_home(_td, "ws")
        _r = _r13_run("finish.py", ["--file", _m2_md(_td, " \n\t\n")], home=_h)
        assert _r.returncode == 2 and b"Traceback" not in _r.stderr and \
            "порожній".encode() in _r.stderr, (_r.returncode, _r.stderr)
        assert not [f for f in os.listdir(os.path.join(_h, "cache")) if f.endswith(".md")]

        _bw = os.path.join(_td, "bw")
        open(_bw, "w", encoding="utf-8").write("#!/bin/sh\nexit 0\n")
        os.chmod(_bw, 0o755)
        _cfg = _BWCFG % (json.dumps(_bw), json.dumps(os.path.join(_td, "none.db")))
        _h = _m2_home(_td, "naive", _cfg)
        _m2_in(_h, _TD, _m2dt.datetime.now(_m2dt.timezone.utc).replace(tzinfo=None)
               .isoformat(timespec="seconds"))
        _r = _r13_run("finish.py", ["--file", _m2_md(_td)], home=_h)
        assert _r.returncode == 0 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
        assert os.path.exists(os.path.join(_h, "cache", f"{_TD}.md"))

        _h = _m2_home(_td, "expdate", _cfg)
        _m2_in(_h, _YD)
        _r = _r13_run("finish.py", ["--file", _m2_md(_td), "--date", "2030-01-05"], home=_h)
        assert _r.returncode == 3 and "немає входу".encode() in _r.stderr, (
            _r.returncode, _r.stderr)
        assert not [f for f in os.listdir(os.path.join(_h, "cache")) if f.endswith(".md")]

        _h = _m2_home(_td, "topic", _cfg)
        _m2_in(_h, _YD)
        _r = _r13_run("finish.py", ["--file", _m2_md(_td), "--mode", "topic"], home=_h)
        assert _r.returncode == 0 and "режим".encode() in _r.stderr, (_r.returncode, _r.stderr)
        assert os.path.exists(os.path.join(_h, "cache", f"{_TD}.md"))
        assert not os.path.exists(os.path.join(_h, "cache", f"{_YD}.md"))

    # G-M2-3: news_config load/resolve edges — comment-only, missing file, non-map root
    with tempfile.TemporaryDirectory() as _td:
        _h = _r13_home(_td, "comment", "# лише коментар\n", profiles=False)
        _r = _r13_run("feeds.py", ["list"], home=_h)
        assert _r.returncode == 0 and b"Traceback" not in _r.stderr and \
            b"0/0" in _r.stdout, (_r.returncode, _r.stderr, _r.stdout)

        _h = os.path.join(_td, "missingcfg")
        os.makedirs(os.path.join(_h, "cache"))
        _r = _r13_run("feeds.py", ["list"], home=_h)
        assert _r.returncode == 0 and b"0/0" in _r.stdout, (_r.returncode, _r.stderr, _r.stdout)

        _inp = os.path.join(_td, "slots_in.json")
        json.dump({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}]},
                  open(_inp, "w", encoding="utf-8"), ensure_ascii=False)
        _cfg = os.path.join(_td, "rootlist.yaml")
        open(_cfg, "w", encoding="utf-8").write("- a\n- b\n")
        _r = _r13_run("slots.py", ["--input", _inp, "--config", _cfg], home=_td)
        assert _r.returncode == 2 and b"Traceback" not in _r.stderr and \
            "не мапа".encode() in _r.stderr, (_r.returncode, _r.stderr)
