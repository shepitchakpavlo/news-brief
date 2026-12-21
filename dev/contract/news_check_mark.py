"""news_check_mark.py — per-article `read <id>` marking contract (no bulk read-all)."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from datetime import date, datetime, timezone

from news_check_util import _r13_run


def _home(td, name, config_extra="", adapter="blogwatcher", explicit=True,
          fail_id=None):
    h = os.path.join(td, name)
    cache = os.path.join(h, "cache")
    os.makedirs(cache)
    db = os.path.join(h, "bw.db")
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE articles (id INTEGER PRIMARY KEY, url TEXT, is_read INTEGER);"
        "INSERT INTO articles (id, url, is_read) VALUES (1,'https://a/1',0),"
        "(2,'https://a/2',0),(3,'https://a/3',NULL),(4,'https://a/4',1);")
    con.commit()
    con.close()
    bw = os.path.join(h, "bw")
    log = os.path.join(h, "bw.log")
    fail = f'if [ "$*" = "--db {db} read {fail_id}" ]; then exit 1; fi\n' if fail_id else ""
    open(bw, "w", encoding="utf-8").write(
        "#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + log + "\n" + fail + "exit 0\n")
    os.chmod(bw, 0o755)
    src = "sources:\n"
    if explicit:
        src += f"  adapter: {adapter}\n"
    src += "  bw_bin: %s\n  bw_db: %s\n" % (json.dumps(bw), json.dumps(db))
    open(os.path.join(h, "config.yaml"), "w", encoding="utf-8").write(
        "version: 1\n" + src + config_extra)
    md = os.path.join(h, "digest.md")
    open(md, "w", encoding="utf-8").write("- item https://a/1\n")
    return {"home": h, "cache": cache, "db": db, "log": log, "md": md}


def _setin(fx, articles, day=None):
    d = day or date.today().isoformat()
    obj = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "unread_count": len(articles), "articles": articles}
    open(os.path.join(fx["cache"], f"input_{d}.json"), "w", encoding="utf-8").write(
        json.dumps(obj, ensure_ascii=False))


def _fin(fx, extra=None):
    return _r13_run("finish.py", ["--file", fx["md"]] + list(extra or []), home=fx["home"])


def _loglines(fx):
    if not os.path.exists(fx["log"]):
        return []
    return [ln for ln in open(fx["log"], encoding="utf-8").read().splitlines() if ln.strip()]


_ARTS = [{"id": 1, "url": "https://a/1"}, {"id": 2, "url": "https://a/2"},
         {"id": 3, "url": "https://a/3"}]

with tempfile.TemporaryDirectory() as _td:
    # only the cited article id is read; unreferenced unread ids stay untouched
    fx = _home(_td, "cited_one")
    _setin(fx, _ARTS)
    r = _fin(fx)
    assert r.returncode == 0, (r.returncode, r.stderr)
    lines = _loglines(fx)
    assert len(lines) == 1 and lines[0].endswith(" read 1"), lines
    assert "read: 1 marked, 0 skipped" in r.stdout.decode("utf-8", "replace"), r.stdout
    assert "read-all" not in " ".join(lines)
    assert os.path.exists(os.path.join(fx["cache"], f"{date.today().isoformat()}.md"))

    # two cited urls → two individual read calls, in id order
    fx = _home(_td, "cited_two")
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write("- one https://a/1\n- two https://a/2\n")
    r = _fin(fx)
    assert r.returncode == 0, (r.returncode, r.stderr)
    lines = _loglines(fx)
    assert [ln.split(" read ")[-1] for ln in lines] == ["1", "2"], lines

    # already-read id cited → skipped, no read call for it
    fx = _home(_td, "already_read")
    _setin(fx, _ARTS + [{"id": 4, "url": "https://a/4"}])
    open(fx["md"], "w", encoding="utf-8").write("- read https://a/4\n")
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx), (r.returncode, r.stderr, _loglines(fx))
    assert "read: 0 marked, 1 skipped" in r.stdout.decode("utf-8", "replace"), r.stdout

    # brief cites none of the input URLs → skipped with reason, archive written
    fx = _home(_td, "not_cited")
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write("- unrelated https://other/1\n")
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx), (r.returncode, r.stderr)
    assert "не цитує" in r.stderr.decode("utf-8", "replace"), r.stderr

    # input without integer ids (old format) → skipped
    fx = _home(_td, "old_format")
    _setin(fx, [{"url": "https://a/1"}])
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx) and "цілого id" in r.stderr.decode("utf-8", "replace"), r.stderr

    # no `- ` items → skipped
    fx = _home(_td, "no_bullets")
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write("plain text, no items\n")
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx) and "немає пунктів" in r.stderr.decode("utf-8", "replace"), r.stderr

    # --no-read-all → archive only, never marks
    fx = _home(_td, "no_flag")
    _setin(fx, _ARTS)
    r = _fin(fx, ["--no-read-all"])
    assert r.returncode == 0 and not _loglines(fx), (r.returncode, r.stderr)

    # adapter none / not explicit → never marks
    fx = _home(_td, "adapter_none", adapter="none")
    _setin(fx, _ARTS)
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx) and "не blogwatcher" in r.stderr.decode("utf-8", "replace"), r.stderr
    fx = _home(_td, "not_explicit", explicit=False)
    _setin(fx, _ARTS)
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx) and "не задано явно" in r.stderr.decode("utf-8", "replace"), r.stderr

    # failed read on one id: the rest are still attempted and exit is 1
    fx = _home(_td, "fail_mid", fail_id=2)
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write("- a https://a/1\n- b https://a/2\n- c https://a/3\n")
    r = _fin(fx)
    ids = [ln.split(" read ")[-1] for ln in _loglines(fx)]
    assert r.returncode == 1 and ids == ["1", "2", "3"], (r.returncode, ids, r.stderr)
    assert "read: 2 marked, 0 skipped" in r.stdout.decode("utf-8", "replace") and "1 failed" in r.stdout.decode("utf-8", "replace"), r.stdout

    # reader DB unread re-check unavailable → marking skipped (archive kept, exit 0)
    fx = _home(_td, "db_error")
    _setin(fx, _ARTS)
    os.remove(fx["db"])
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx), (r.returncode, r.stderr, _loglines(fx))
    assert "не прочитати набір непрочитаних" in r.stderr.decode("utf-8", "replace"), r.stderr
    assert [f for f in os.listdir(fx["cache"]) if f.endswith(".md")], "archive should still be written"

    # stale input → exit 3, no archive, nothing marked
    fx = _home(_td, "stale")
    old = (datetime.now(timezone.utc).replace(microsecond=0)
           - __import__("datetime").timedelta(hours=13)).isoformat()
    open(os.path.join(fx["cache"], f"input_{date.today().isoformat()}.json"), "w",
         encoding="utf-8").write(json.dumps(
             {"generated_at": old, "unread_count": 3, "articles": _ARTS}))
    r = _fin(fx)
    assert r.returncode == 3 and not _loglines(fx), (r.returncode, r.stderr)
    assert not [f for f in os.listdir(fx["cache"]) if f.endswith(".md")]

# regression: exact normalized-URL citation matching (near ids, prefixes, query/fragment, code)
with tempfile.TemporaryDirectory() as _td:
    # near-collision ids 12 vs 123: only the exact cited URL is marked
    fx = _home(_td, "id_collision")
    con = sqlite3.connect(fx["db"])
    con.execute("INSERT INTO articles (id, url, is_read) VALUES (12,'https://a/12',0)")
    con.execute("INSERT INTO articles (id, url, is_read) VALUES (123,'https://a/123',0)")
    con.commit()
    con.close()
    _setin(fx, [{"id": 12, "url": "https://a/12"}, {"id": 123, "url": "https://a/123"}])
    open(fx["md"], "w", encoding="utf-8").write("- item https://a/123\n")
    r = _fin(fx)
    assert r.returncode == 0, (r.returncode, r.stderr)
    assert [ln.split(" read ")[-1] for ln in _loglines(fx)] == ["123"], _loglines(fx)

    # prefix collision: citing https://a/12 does not cite https://a/123
    fx = _home(_td, "prefix_collision")
    con = sqlite3.connect(fx["db"])
    con.execute("INSERT INTO articles (id, url, is_read) VALUES (12,'https://a/12',0)")
    con.execute("INSERT INTO articles (id, url, is_read) VALUES (123,'https://a/123',0)")
    con.commit()
    con.close()
    _setin(fx, [{"id": 12, "url": "https://a/12"}, {"id": 123, "url": "https://a/123"}])
    open(fx["md"], "w", encoding="utf-8").write("- item https://a/12\n")
    r = _fin(fx)
    assert r.returncode == 0, (r.returncode, r.stderr)
    assert [ln.split(" read ")[-1] for ln in _loglines(fx)] == ["12"], _loglines(fx)

    # markdown link destination + trailing-slash normalization still cite the article
    fx = _home(_td, "md_link")
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write("- [x](https://a/1) and https://a/2/\n")
    r = _fin(fx)
    assert r.returncode == 0, (r.returncode, r.stderr)
    assert [ln.split(" read ")[-1] for ln in _loglines(fx)] == ["1", "2"], _loglines(fx)

    # query/fragment/embedded/code occurrences never cite the plain article URL
    fx = _home(_td, "non_citations")
    _setin(fx, _ARTS)
    open(fx["md"], "w", encoding="utf-8").write(
        "- https://a/1?utm=1\n"
        "- https://a/1#sec\n"
        "- https://evil/?u=https://a/1\n"
        "- prefixhttps://a/1\n"
        "- `https://a/1`\n"
        "```\n- https://a/1\n```\n")
    r = _fin(fx)
    assert r.returncode == 0 and not _loglines(fx), (r.returncode, r.stderr, _loglines(fx))
    assert "не цитує" in r.stderr.decode("utf-8", "replace"), r.stderr
