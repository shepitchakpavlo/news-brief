"""news_check_e2e.py — end-to-end prep → select → finish fixture (per-id read)."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile

from news_check_base import HAS_YAML
from news_check_util import _r13_run

if HAS_YAML:
    # G5/G8 + e2e: prep (DB path with # % space, orphan) → select → finish (per-id read)
    with tempfile.TemporaryDirectory() as _td:
        _h = os.path.join(_td, "e2e home")
        os.makedirs(os.path.join(_h, "cache"))
        _db = os.path.join(_h, "reader #1 %20.db")
        _con = sqlite3.connect(_db)
        _con.executescript(
            "CREATE TABLE blogs (id INTEGER PRIMARY KEY, name TEXT, url TEXT, feed_url TEXT);"
            "CREATE TABLE articles (id INTEGER PRIMARY KEY, blog_id INTEGER, title TEXT, url TEXT,"
            " published_date TEXT, categories TEXT, is_read INTEGER);"
            "INSERT INTO blogs (id,name,url,feed_url) VALUES (1,'Feed A','https://a','https://a/feed');"
            "INSERT INTO articles (blog_id,title,url,published_date,categories,is_read) VALUES"
            " (1,'Курс долара зростає','https://a/1','2026-12-20','fx',0),"
            " (1,'Інша новина','https://a/2','2026-12-20','',NULL),"
            " (99,'Сирітська стаття','https://a/3','2026-12-20','',0),"
            " (1,'Прочитана','https://a/4','2026-12-20','',1);")
        _con.commit()
        _con.close()
        _fake = os.path.join(_h, "bw")
        _log = os.path.join(_h, "bw.log")
        _fake_code = ("#!%s\nimport sqlite3, sys\n"
                      "open(%r, 'a', encoding='utf-8').write(' '.join(sys.argv[1:]) + '\\n')\n"
                      "a = sys.argv\n"
                      "if len(a) >= 5 and a[-2] == 'read':\n"
                      "    c = sqlite3.connect(%r)\n"
                      "    c.execute('UPDATE articles SET is_read=1 WHERE id=?', (int(a[-1]),))\n"
                      "    c.commit(); c.close()\n" % (sys.executable, _log, _db))
        open(_fake, "w", encoding="utf-8").write(_fake_code)
        os.chmod(_fake, 0o755)
        open(os.path.join(_h, "config.yaml"), "w", encoding="utf-8").write(
            "version: 1\ncap: 5\nsections: [S1, S2, S3]\n"
            "sources:\n  adapter: blogwatcher\n  bw_bin: %s\n  bw_db: %s\n"
            "feeds:\n  auto_sync: false\n  feeds:\n    - {name: F, url: \"https://a/feed\", topic: t}\n"
            % (json.dumps(_fake), json.dumps(_db)))
        open(os.path.join(_h, "interests.md"), "w", encoding="utf-8").write("## Активні теми\n- тест\n")
        open(os.path.join(_h, "feedback.md"), "w", encoding="utf-8").write("## Правила\n")
        _r = _r13_run("digest.py", ["prep", "--home", _h, "--no-scan"])
        assert _r.returncode == 0, (_r.returncode, _r.stderr, _r.stdout)
        _inputs = [f for f in os.listdir(os.path.join(_h, "cache")) if f.startswith("input_")]
        assert len(_inputs) == 1, _inputs
        _indata = json.load(open(os.path.join(_h, "cache", _inputs[0]), encoding="utf-8"))
        assert _indata["unread_count"] == 3, _indata["unread_count"]
        assert {a["id"] for a in _indata["articles"]} == {1, 2, 3}, _indata["articles"]
        assert {a["url"] for a in _indata["articles"]} == {"https://a/1", "https://a/2", "https://a/3"}
        _cpath = os.path.join(_td, "cands.json")
        json.dump({"candidates": [
            {"id": "c1", "tier": "red", "title": "Удар по енергетиці", "tags": "",
             "section": "S1"},
            {"id": "c2", "tier": "yellow", "title": "Курс долара: тариф", "tags": "",
             "section": "S2"}],
            "counts": {"articles": 3, "clusters": 2, "relevant": 2}},
            open(_cpath, "w", encoding="utf-8"), ensure_ascii=False)
        _rpath = os.path.join(_td, "result.json")
        _r = _r13_run("digest.py", ["select", "--input", _cpath, "--config",
                                    os.path.join(_h, "config.yaml"), "--out", _rpath])
        assert _r.returncode == 0, (_r.returncode, _r.stderr)
        _res = json.load(open(_rpath, encoding="utf-8"))
        assert _res["published"] == ["c1", "c2"], _res
        assert _res["counts"]["fx"] == 1 and _res["counts"]["security"] == 1, _res["counts"]
        assert _res["footer"]["X"] == 2 and _res["footer"]["formula"], _res["footer"]
        _md = os.path.join(_td, "digest.md")
        # brief cites articles 1 and 2 only; orphan article 3 is never cited → stays unread
        open(_md, "w", encoding="utf-8").write("- c1 https://a/1\n- c2 https://a/2\n")
        _r = _r13_run("digest.py", ["finish", "--home", _h, "--file", _md])
        assert _r.returncode == 0, (_r.returncode, _r.stderr, _r.stdout)
        assert not os.path.exists(os.path.join(_h, "cache", "state.json")), \
            "finish must not write state"
        _con = sqlite3.connect(_db)
        _left = [r[0] for r in _con.execute(
            "SELECT id FROM articles WHERE COALESCE(is_read,0)=0 ORDER BY id").fetchall()]
        _con.close()
        assert _left == [3], ("only cited ids may be marked read; orphan stays unread", _left)
        _logged = open(_log, encoding="utf-8").read()
        assert "read-all" not in _logged, _logged
        assert "read 1" in _logged and "read 2" in _logged, _logged
        _arch = [f for f in os.listdir(os.path.join(_h, "cache")) if f.endswith(".md")]
        assert len(_arch) == 1 and open(os.path.join(_h, "cache", _arch[0]), encoding="utf-8"
                                        ).read() == "- c1 https://a/1\n- c2 https://a/2\n", _arch
        assert _r13_run("digest.py", []).returncode == 2

if HAS_YAML:
    # M1 G1: default home reads the pre-v3 profile fallback only when own files are absent
    import subprocess
    from reader_env import env_map
    from news_check_util import SCRIPTS
    with tempfile.TemporaryDirectory() as _td:
        _hd = os.path.join(_td, ".hermes")
        _h = os.path.join(_hd, "news-digest")
        os.makedirs(os.path.join(_h, "cache"))
        open(os.path.join(_h, "config.yaml"), "w", encoding="utf-8").write(
            "version: 1\nsources:\n  adapter: none\n")
        open(os.path.join(_hd, "news-interests.md"), "w", encoding="utf-8").write(
            "## Активні теми\n- LEGACY-INTERESTS-MARK\n")
        open(os.path.join(_hd, "news-feedback.md"), "w", encoding="utf-8").write(
            "## Правила\n- LEGACY-FEEDBACK-MARK\n")
        _env = env_map()
        _env.pop("NEWS_DIGEST_HOME", None)
        _env["HOME"] = _td
        _pp = os.pathsep.join(p for p in sys.path if p)
        _env["PYTHONPATH"] = _pp    # keep yaml importable under the temp HOME
        _r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "prep.py"), "--no-scan"],
                            capture_output=True, text=True, env=_env)
        assert _r.returncode == 0, (_r.returncode, _r.stderr)
        _fs = [f for f in os.listdir(os.path.join(_h, "cache")) if f.startswith("input_")]
        assert len(_fs) == 1, _fs
        _in = json.load(open(os.path.join(_h, "cache", _fs[0]), encoding="utf-8"))
        assert "LEGACY-INTERESTS-MARK" in _in["interests"], _in["interests"]
        assert "LEGACY-FEEDBACK-MARK" in _in["feedback"], _in["feedback"]
        # explicit --home never reads the legacy fallback
        _hx = os.path.join(_td, "other-home")
        os.makedirs(os.path.join(_hx, "cache"))
        open(os.path.join(_hx, "config.yaml"), "w", encoding="utf-8").write(
            "version: 1\nsources:\n  adapter: none\n")
        _r = _r13_run("prep.py", ["--no-scan", "--home", _hx],
                      env_extra={"HOME": _td, "PYTHONPATH": _pp})
        assert _r.returncode == 0, (_r.returncode, _r.stderr)
        _fx = [f for f in os.listdir(os.path.join(_hx, "cache")) if f.startswith("input_")]
        _inx = json.load(open(os.path.join(_hx, "cache", _fx[0]), encoding="utf-8"))
        assert "LEGACY-" not in _inx["interests"] and "LEGACY-" not in _inx["feedback"], _inx
