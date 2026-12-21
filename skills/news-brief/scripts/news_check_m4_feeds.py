"""news_check_m4_feeds.py — round-M4 contract: feeds selftest/list summary, fingerprint, corrupt DB."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
from pathlib import Path

import feeds_core as fc
from news_check_util import _r13_home, _r13_run


# G-M4-6: CLI selftest exits 0 with exactly its ok line
with tempfile.TemporaryDirectory() as _td:
    _h = _r13_home(_td, "f1", "version: 1\nsources:\n  adapter: none\n", profiles=False)
    _r = _r13_run("feeds.py", ["selftest", "--home", _h], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    assert _r.stdout.strip() == b"feeds: selftest ok", _r.stdout

# G-M4-15: list summary literal "у читачі"
with tempfile.TemporaryDirectory() as _td:
    _h = _r13_home(_td, "f4", "version: 1\nsources:\n  adapter: none\n"
                              "  bw_db: /nonexistent-m4-feeds.db\n"
                              "feeds:\n  feeds:\n    - {name: A, url: 'https://a/feed'}\n",
                   profiles=False)
    _r = _r13_run("feeds.py", ["list", "--home", _h], home=_h)
    assert _r.returncode == 0, (_r.returncode, _r.stderr)
    _txt = _r.stdout.decode("utf-8")
    assert "feeds: 0/1 у читачі, усього стрічок 0" in _txt, _txt

# G-M4-16: fingerprint is 16 hex chars; corrupt reader DB warns to stderr
with tempfile.TemporaryDirectory() as _td:
    _home = Path(_td)
    _fp = fc.fingerprint(_home, {"feeds": {"feeds": [
        {"name": "A", "url": "https://a/feed"}]}})
    assert isinstance(_fp, str) and re.fullmatch(r"[0-9a-f]{16}", _fp), _fp
    _db = _home / "corrupt.db"
    _db.write_bytes(b"not a sqlite database")
    _buf = io.StringIO()
    with contextlib.redirect_stderr(_buf):
        _got = fc.tracked(_db)
    assert _got == {}, _got
    assert "БД не читається" in _buf.getvalue(), _buf.getvalue()
