#!/usr/bin/env python3
"""Sync the reader's feeds from the skill config.

Why: topics in `interests.md` change, but the feeds in the reader do not. This script
makes the feed set derived from the config, idempotently: it only adds missing ones.

  python3 scripts/feeds.py list              # config vs reader
  python3 scripts/feeds.py sync [--apply]    # without --apply it is a plan only
  python3 scripts/feeds.py fingerprint       # fingerprint of interests.md + feeds

`prep.py` calls `sync --apply` itself when the fingerprint changes (feeds.auto_sync).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_HOME = "~/.hermes/news-digest"
DEFAULT_DB = "~/.blogwatcher-cli/blogwatcher-cli.db"
STATE = "feeds_state.json"
ENV_HOME = os.environ.get("NEWS_DIGEST_HOME")     # read once at import, outside the sync path


def home_dir(override: str | None = None) -> Path:
    return Path(override or ENV_HOME or DEFAULT_HOME).expanduser()


def load(home: Path) -> dict:
    f = home / "config.yaml"
    if yaml is None or not f.exists():
        return {}
    try:
        return yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except Exception as e:  # noqa: BLE001
        print(f"feeds: cannot read config ({type(e).__name__})", file=sys.stderr)
        return {}


def wanted(cfg: dict) -> list[dict]:
    """`feeds.feeds` — a list of {name, url, topic?}; url = the feed address."""
    out = []
    for item in ((cfg.get("feeds") or {}).get("feeds") or []):
        if isinstance(item, str):
            item = {"name": item, "url": item}
        if not isinstance(item, dict) or not item.get("url"):
            continue
        out.append({"name": str(item.get("name") or item["url"]).strip(),
                    "url": str(item["url"]).strip(),
                    "topic": str(item.get("topic") or "").strip()})
    return out


def db_path(cfg: dict) -> Path:
    src = cfg.get("sources") or {}
    return Path(str(src.get("bw_db") or DEFAULT_DB)).expanduser()


def resolve_reader_bin(value: str):
    """Resolve `sources.bw_bin` (or `blogwatcher-cli`) to a validated absolute executable path.

    argv-list only (no shell=True); returns None when missing or not an executable file.
    """
    raw = (value or "").strip()
    try:
        if raw:
            if os.sep not in raw and (os.altsep is None or os.altsep not in raw):
                cand = Path(shutil.which(raw) or "")
            else:
                cand = Path(raw).expanduser()
        else:
            cand = Path(shutil.which("blogwatcher-cli") or "")
        if not str(cand) or not cand.is_file() or not os.access(cand, os.X_OK):
            return None
        return cand.resolve()
    except (OSError, ValueError):
        return None


def tracked(db: Path) -> dict[str, str]:
    """feed_url/url → name for feeds that are already tracked."""
    if not db.exists():
        return {}
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = con.execute("SELECT name, url, COALESCE(feed_url,'') FROM blogs").fetchall()
        con.close()
    except sqlite3.Error as e:
        print(f"feeds: cannot read DB ({e})", file=sys.stderr)
        return {}
    out = {}
    for name, url, feed in rows:
        out[(feed or url).rstrip("/")] = name
        out[url.rstrip("/")] = name
    return out


def fingerprint(home: Path, cfg: dict) -> str:
    h = hashlib.sha256()
    f = home / "interests.md"
    h.update(f.read_bytes() if f.exists() else b"")
    h.update(json.dumps(wanted(cfg), sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()[:16]


def sync(home: Path, cfg: dict, apply: bool) -> int:
    if str(((cfg.get("sources") or {}).get("adapter") or "blogwatcher")).lower() != "blogwatcher":
        print("feeds: adapter is not blogwatcher — no reader, feeds are not added")
        return 0
    reader, db = resolve_reader_bin(str((cfg.get("sources") or {}).get("bw_bin") or "")), db_path(cfg)
    have = tracked(db)
    todo = [w for w in wanted(cfg) if w["url"].rstrip("/") not in have]
    if not reader:
        print("feeds: blogwatcher-cli not found or not executable — "
              "set sources.bw_bin to an executable file; nothing to add feeds with",
              file=sys.stderr)
        return 1
    if not todo:
        print(f"feeds: all {len(wanted(cfg))} feeds are already in the reader")
        return 0
    for w in todo:
        print(f"feeds: + {w['name']} <{w['url']}>" + (f"  [{w['topic']}]" if w["topic"] else ""))
    if not apply:
        print("feeds: plan above; add with --apply")
        return 0
    failed = 0
    for w in todo:
        # argv list, shell=False, path validated: `reader` is an absolute executable Path
        # returned by resolve_reader_bin (no shell, no env-derived arguments).
        argv = [str(reader), "--db", str(db), "add", w["name"], w["url"]]
        argv += ["--feed-url", w["url"]]
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120, shell=False)
        if r.returncode != 0:
            failed += 1
            print(f"feeds: ! {w['name']}: {(r.stderr or r.stdout).strip()[:160]}", file=sys.stderr)
    print(f"feeds: added {len(todo) - failed} of {len(todo)}")
    return 1 if failed else 0


def auto_sync(home: Path, cfg: dict) -> None:
    """Called from prep.py: sync only when the topics or the feed set changed."""
    if not (cfg.get("feeds") or {}).get("auto_sync", True):
        return
    state = home / "cache" / STATE
    fp = fingerprint(home, cfg)
    try:
        seen = json.loads(state.read_text(encoding="utf-8")).get("fingerprint")
    except Exception:  # noqa: BLE001
        seen = None
    if seen == fp:
        return
    print("feeds: topics or feeds changed — syncing the reader")
    rc = sync(home, cfg, apply=True)
    if rc == 0:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"fingerprint": fp}, indent=2) + "\n", encoding="utf-8")


def selftest() -> int:
    """Minimal check of parsing and URL normalisation — no network, no DB."""
    cfg = {"feeds": {"feeds": ["https://a/feed", {"name": "B", "url": "https://b/feed/", "topic": "t"}]},
           "sources": {"bw_db": "/nonexistent.db"}}
    w = wanted(cfg)
    assert [x["url"] for x in w] == ["https://a/feed", "https://b/feed/"], w
    assert w[0]["name"] == "https://a/feed" and w[1]["topic"] == "t", w
    assert wanted({"feeds": {"feeds": [{"name": "no-url"}]}}) == [], "an entry without url must be dropped"
    # a feed differing only by a trailing slash must not count as new
    have = {"https://b/feed": "B"}
    todo = [x for x in w if x["url"].rstrip("/") not in have]
    assert [x["name"] for x in todo] == ["https://a/feed"], f"trailing slash produced a false new feed: {todo}"
    print("feeds: selftest ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Reader feeds from the skill config")
    ap.add_argument("cmd", choices=["list", "sync", "fingerprint", "selftest"], nargs="?", default="list")
    ap.add_argument("--home")
    ap.add_argument("--apply", action="store_true", help="actually add the feeds to the reader")
    args = ap.parse_args()
    home = home_dir(args.home)
    cfg = load(home)
    if args.cmd == "fingerprint":
        print(fingerprint(home, cfg))
        return 0
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "list":
        have, want = tracked(db_path(cfg)), wanted(cfg)
        if not want:
            print("feeds: no `feeds.feeds` block in config.yaml — nothing to sync")
        for w in want:
            mark = "✓" if w["url"].rstrip("/") in have else "·"
            print(f" {mark} {w['name']:26s} {w['url']}" + (f"   [{w['topic']}]" if w["topic"] else ""))
        print(f"feeds: {sum(1 for w in want if w['url'].rstrip('/') in have)}/{len(want)} in the reader, "
              f"total feeds {len({v for v in have.values()})}")
        return 0
    return sync(home, cfg, args.apply)


if __name__ == "__main__":
    sys.exit(main())
