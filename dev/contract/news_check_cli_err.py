"""news_check_cli_err.py — finish stdio, slots/feeds/prep error paths."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile

from news_check_base import HAS_YAML
from news_check_util import _r13_home, _r13_run

# G1: finish --stdin/--file non-UTF-8 → exit 2, no archive; C-locale valid UTF-8 → archive
with tempfile.TemporaryDirectory() as _td:
    _h = _r13_home(_td, "g1", "version: 1\nsources:\n  adapter: none\n")
    _r = _r13_run("finish.py", ["--stdin"], home=_h, input_bytes=b"- \xff\xfe\n")
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
    _bad = os.path.join(_td, "bad.md")
    open(_bad, "wb").write(b"\xffheadline\n")
    _r = _r13_run("finish.py", ["--file", _bad], home=_h)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
    assert not os.listdir(os.path.join(_h, "cache")), os.listdir(os.path.join(_h, "cache"))
    _text = "- крапка\n".encode("utf-8")
    _r = _r13_run("finish.py", ["--stdin"], home=_h, input_bytes=_text,
                  env_extra={"LC_ALL": "C", "PYTHONUTF8": "0"})
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _mds = [f for f in os.listdir(os.path.join(_h, "cache")) if f.endswith(".md")]
    assert len(_mds) == 1, _mds
    assert open(os.path.join(_h, "cache", _mds[0]), "rb").read() == _text

if HAS_YAML:
    # G2: digest select without --config uses $NEWS_DIGEST_HOME/config.yaml
    with tempfile.TemporaryDirectory() as _td:
        _h = _r13_home(_td, "g2", "version: 1\ncap: 2\nsecurity_ceiling: 2\n"
                                  "quotas:\n  security:\n    max_slots: 2\n")
        _inp = os.path.join(_td, "g2.json")
        json.dump({"candidates": [{"id": f"y{i}", "tier": "yellow", "title": "Інша"}
                                  for i in range(5)]},
                  open(_inp, "w", encoding="utf-8"), ensure_ascii=False)
        _r = _r13_run("digest.py", ["select", "--input", _inp], home=_h)
        assert _r.returncode == 0, (_r.returncode, _r.stderr)
        assert len(json.loads(_r.stdout)["published"]) == 2, _r.stdout

# G3: slots.py bad --config YAML and unwritable --out → exit 2, no traceback
with tempfile.TemporaryDirectory() as _td:
    _inp = os.path.join(_td, "g3.json")
    json.dump({"candidates": [{"id": "a", "tier": "yellow", "title": "інше"}]},
              open(_inp, "w", encoding="utf-8"), ensure_ascii=False)
    _bady = os.path.join(_td, "bad.yaml")
    open(_bady, "w", encoding="utf-8").write("version: [unclosed\n")
    _r = _r13_run("slots.py", ["--input", _inp, "--config", _bady], home=_td)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
    _r = _r13_run("slots.py", ["--input", _inp, "--out", os.path.join(_td, "nope", "x.json")],
                  home=_td)
    assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)

if HAS_YAML:
    # G4: feeds.py on broken/non-map config → exit 2; empty vs missing block
    with tempfile.TemporaryDirectory() as _td:
        _hb = _r13_home(_td, "g4b", "version: [unclosed\n")
        for _cmd in ("list", "fingerprint", "sync"):
            _r = _r13_run("feeds.py", [_cmd], home=_hb)
            assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (
                _cmd, _r.returncode, _r.stderr)
        _hl = _r13_home(_td, "g4l", "- a\n- b\n")
        _r = _r13_run("feeds.py", ["list"], home=_hl)
        assert _r.returncode == 2 and b"Traceback" not in _r.stderr, (_r.returncode, _r.stderr)
        _he = _r13_home(_td, "g4e", "version: 1\nfeeds:\n  feeds: []\n")
        _r = _r13_run("feeds.py", ["list"], home=_he)
        assert _r.returncode == 0 and "порожній" in _r.stdout.decode("utf-8"), _r.stdout
        _hn = _r13_home(_td, "g4n", "version: 1\nsources:\n  adapter: none\n")
        _r = _r13_run("feeds.py", ["list"], home=_hn)
        assert _r.returncode == 0 and "немає блоку" in _r.stdout.decode("utf-8"), _r.stdout

    # G7/G12: missing profile warns loudly; empty feeds.feeds warns in prep; unreadable
    with tempfile.TemporaryDirectory() as _td:
        _h = _r13_home(_td, "g7", "version: 1\nsources:\n  adapter: none\n", profiles=False)
        _r = _r13_run("prep.py", ["--no-scan"], home=_h)
        assert _r.returncode == 0 and "профіль:" in _r.stderr.decode("utf-8"), _r.stderr
        _h2 = _r13_home(_td, "g7b", "version: 1\nsources:\n  adapter: none\n")
        _ip = os.path.join(_h2, "interests.md")
        os.chmod(_ip, 0)
        try:
            _r = _r13_run("prep.py", ["--no-scan"], home=_h2)
        finally:
            os.chmod(_ip, 0o600)
        assert _r.returncode == 0 and "не читається" in _r.stderr.decode("utf-8"), _r.stderr
        _h3 = _r13_home(_td, "g12", "version: 1\nfeeds:\n  feeds: []\n")
        _db3 = os.path.join(_td, "g12.db")
        _c3 = sqlite3.connect(_db3)
        _c3.executescript("CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT);"
                          "CREATE TABLE articles (id INTEGER PRIMARY KEY, blog_id INTEGER,"
                          " title TEXT, url TEXT, published_date TEXT, categories TEXT,"
                          " is_read INTEGER);")
        _c3.commit()
        _c3.close()
        open(os.path.join(_h3, "config.yaml"), "w", encoding="utf-8").write(
            "version: 1\nfeeds:\n  feeds: []\nsources:\n  adapter: blogwatcher\n"
            "  bw_bin: %s\n"
            "  bw_db: %s\n" % (json.dumps(sys.executable), json.dumps(_db3)))
        _r = _r13_run("prep.py", ["--no-scan"], home=_h3)
        assert _r.returncode == 0 and "feeds.feeds` порожній" in _r.stderr.decode("utf-8"), _r.stderr

if HAS_YAML:
    # M1 G3: explicit blogwatcher + missing/non-executable reader → exit 2 before reads/writes
    with tempfile.TemporaryDirectory() as _td:
        for _nm, _bw in (("g3miss", "/nonexistent-bw-m1"), ("g3noexec", os.path.join(_td, "noexec"))):
            if _nm == "g3noexec":
                open(_bw, "w", encoding="utf-8").write("x")
            _h = _r13_home(_td, _nm, "version: 1\nsources:\n  adapter: blogwatcher\n"
                                     "  bw_bin: %s\n" % json.dumps(_bw), profiles=False)
            for _args in (["--no-scan"], ["--no-scan", "--print-config"]):
                _r = _r13_run("prep.py", _args, home=_h)
                assert _r.returncode == 2 and b"Traceback" not in _r.stderr and \
                    b"not an existing executable" in _r.stderr, (
                        _nm, _args, _r.returncode, _r.stderr)
            assert not os.listdir(os.path.join(_h, "cache")), _nm
    # M1 G4: feeds.py list/fingerprint need no explicit adapter; only sync exits 2
    with tempfile.TemporaryDirectory() as _td:
        _h = _r13_home(_td, "g4noad", "version: 1\nsources:\n  bw_db: %s\n"
                      % json.dumps(os.path.join(_td, "none.db")), profiles=False)
        for _cmd in ("list", "fingerprint"):
            _r = _r13_run("feeds.py", [_cmd], home=_h)
            assert _r.returncode == 0 and b"Traceback" not in _r.stderr, (
                _cmd, _r.returncode, _r.stderr)
        _r = _r13_run("feeds.py", ["sync"], home=_h)
        assert _r.returncode == 2 and "не задано явно".encode() in _r.stderr, (_r.returncode, _r.stderr)

