"""news_check_r14c.py — finish.py lifecycle: freshness, mode, guard, archive naming, order."""
from __future__ import annotations

import datetime as _rdt
import json
import os
import sqlite3
import tempfile

from news_check_base import HAS_YAML
from news_check_util import _r13_run


def _finhome(td, name, adapter="blogwatcher", explicit=True):
    h = os.path.join(td, name)
    cache = os.path.join(h, "cache")
    os.makedirs(cache)
    db = os.path.join(h, "bw.db")
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE articles (id INTEGER PRIMARY KEY, url TEXT, is_read INTEGER);"
                      "INSERT INTO articles (id, url, is_read) VALUES (1, 'uX', 0);")
    con.commit()
    con.close()
    fake = os.path.join(h, "bw")
    log = os.path.join(h, "bw.log")
    open(fake, "w", encoding="utf-8").write(
        "#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + log + "\nexit 0\n")
    os.chmod(fake, 0o755)
    src = "sources:\n"
    if explicit:
        src += f"  adapter: {adapter}\n"
    src += "  bw_bin: %s\n  bw_db: %s\n" % (json.dumps(fake), json.dumps(db))
    open(os.path.join(h, "config.yaml"), "w", encoding="utf-8").write("version: 1\n" + src)
    open(os.path.join(h, "digest.md"), "w", encoding="utf-8").write("- item uX\n")
    return {"home": h, "cache": cache, "db": db, "bw": fake, "log": log,
            "md": os.path.join(h, "digest.md")}


def _setin(fx, obj, day=None):
    _d = day or _rdt.date.today().isoformat()
    open(os.path.join(fx["cache"], f"input_{_d}.json"), "w", encoding="utf-8").write(
        json.dumps(obj, ensure_ascii=False))


def _fresh(gen=None):
    return gen or _rdt.datetime.now(_rdt.timezone.utc).isoformat(timespec="seconds")


def _fin(fx, extra=None):
    return _r13_run("finish.py", ["--file", fx["md"]] + list(extra or []), home=fx["home"])


def _log(fx):
    if not os.path.exists(fx["log"]):
        return []
    return [ln for ln in open(fx["log"], encoding="utf-8").read().splitlines() if ln.strip()]


_ARTS = [{"id": 1, "url": "uX"}]

if HAS_YAML:
    with tempfile.TemporaryDirectory() as _td:
        # stale/invalid/missing input → exit 3, no archive, no marking
        _old = (_rdt.datetime.now(_rdt.timezone.utc) - _rdt.timedelta(hours=13)).isoformat(
            timespec="seconds")
        for _nm, _inp, _msg in (
                ("stale", {"generated_at": _old, "articles": _ARTS}, "застарілий"),
                ("missing_gen", {"articles": _ARTS}, "generated_at"),
                ("bad_gen", {"generated_at": "not-a-date", "articles": _ARTS},
                 "невалідний generated_at"),
                ("nonmap_input", [], "не мапа")):
            _fx = _finhome(_td, _nm)
            _setin(_fx, _inp)
            _r = _fin(_fx)
            assert _r.returncode == 3 and _msg.encode() in _r.stderr, (
                _nm, _r.returncode, _r.stderr)
            assert not [f for f in os.listdir(_fx["cache"]) if f.endswith(".md")], _nm
            assert not _log(_fx), (_nm, "read ran on stale input")
        _fx = _finhome(_td, "badjson")
        open(os.path.join(_fx["cache"], f"input_{_rdt.date.today().isoformat()}.json"),
             "w", encoding="utf-8").write("{bad")
        _r = _fin(_fx)
        assert _r.returncode == 3 and "не парситься".encode() in _r.stderr, (_r.returncode, _r.stderr)

        # adapter none: freshness never applies even with old input
        _fx = _finhome(_td, "none_old", adapter="none")
        _setin(_fx, {"generated_at": _old, "articles": _ARTS})
        _r = _fin(_fx)
        assert _r.returncode == 0 and os.path.exists(
            os.path.join(_fx["cache"], f"{_rdt.date.today().isoformat()}.md")), (
            _r.returncode, _r.stderr)
        assert not _log(_fx), "adapter none must not mark read"

        # mode topic/urls: no freshness, never marks
        for _mode in ("topic", "urls"):
            _fx = _finhome(_td, f"mode_{_mode}")
            _setin(_fx, {"generated_at": _old, "articles": _ARTS})
            _r = _fin(_fx, ["--mode", _mode])
            assert _r.returncode == 0, (_mode, _r.returncode, _r.stderr)
            assert os.path.exists(os.path.join(
                _fx["cache"], f"{_rdt.date.today().isoformat()}.md")), _mode
            assert not _log(_fx), (_mode, "read ran in mode", _mode)
            assert "режим".encode() in _r.stderr, (_mode, _r.stderr)

        # explicit adapter guard: sources without adapter → no marking
        _fx = _finhome(_td, "no_explicit", explicit=False)
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS})
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx), (_r.returncode, _r.stderr)
        assert "не задано явно".encode() in _r.stderr, _r.stderr

        # adapter none explicit guard: no marking even with matching queue
        _fx = _finhome(_td, "none_guard", adapter="none")
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS})
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx), (_r.returncode, _r.stderr)
        assert "не blogwatcher".encode() in _r.stderr, _r.stderr

        # no bullets / brief cites other URL / non-int id / input without urls
        _fx = _finhome(_td, "nodash")
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS})
        open(_fx["md"], "w", encoding="utf-8").write("no bullets here\n")
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx) and \
            "немає пунктів".encode() in _r.stderr, (_r.returncode, _r.stderr)
        _fx = _finhome(_td, "other_url")
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS})
        open(_fx["md"], "w", encoding="utf-8").write("- item https://other\n")
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx) and "не цитує".encode() in _r.stderr, _r.stderr
        _fx = _finhome(_td, "no_id")
        _setin(_fx, {"generated_at": _fresh(), "articles": [{"url": "uX"}]})
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx) and "цілого id".encode() in _r.stderr, _r.stderr
        _fx = _finhome(_td, "no_urls")
        _setin(_fx, {"generated_at": _fresh(), "articles": [{"id": 1}]})
        _r = _fin(_fx)
        assert _r.returncode == 0 and not _log(_fx) and "URL статей".encode() in _r.stderr, _r.stderr

        # missing default-date input with other inputs + archived yesterday (F05)
        _fx = _finhome(_td, "missing_default")
        _yd = (_rdt.date.today() - _rdt.timedelta(days=1)).isoformat()
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS}, day=_yd)
        open(os.path.join(_fx["cache"], f"{_yd}.md"), "w", encoding="utf-8").write("- old\n")
        _r = _fin(_fx)
        assert _r.returncode == 0 and os.path.exists(
            os.path.join(_fx["cache"], f"{_rdt.date.today().isoformat()}.md")), (
            _r.returncode, _r.stderr)

        # repeat same-day finish never overwrites (F11)
        _fx = _finhome(_td, "repeat", adapter="none")
        _setin(_fx, {"generated_at": _fresh(), "articles": []})
        for _txt in ("- one\n", "- two\n", "- three\n"):
            open(_fx["md"], "w", encoding="utf-8").write(_txt)
            assert _fin(_fx).returncode == 0
        _mds = sorted(f for f in os.listdir(_fx["cache"]) if f.endswith(".md"))
        assert len(_mds) == 3, _mds
        assert sorted(open(os.path.join(_fx["cache"], f), encoding="utf-8").read()
                      for f in _mds) == ["- one\n", "- three\n", "- two\n"], _mds

        # archive failure happens BEFORE any marking (F16 order)
        _fx = _finhome(_td, "order")
        _setin(_fx, {"generated_at": _fresh(), "articles": _ARTS})
        os.chmod(_fx["cache"], 0o500)
        try:
            _r = _fin(_fx)
        finally:
            os.chmod(_fx["cache"], 0o700)
        assert _r.returncode == 2, (_r.returncode, _r.stderr)
        assert not _log(_fx), "marking ran even though archive failed"
