#!/usr/bin/env python3
"""feeds.py — sync the reader's feeds from the skill config (add-only).

  python3 scripts/feeds.py list              # config vs reader
  python3 scripts/feeds.py sync [--apply]    # without --apply it is a plan only
  python3 scripts/feeds.py fingerprint       # fingerprint of interests.md + feeds
  python3 scripts/feeds.py selftest          # no network, no DB
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import news_config as ncfg  # noqa: E402
from feeds_core import (STATE, auto_sync, bw_bin, db_path, fingerprint,  # noqa: E402,F401
                        load, sync, tracked, wanted)
from reader_env import env_home  # noqa: E402


def home_dir(override: str | None = None) -> Path:
    return ncfg.home_dir(override or env_home())


def selftest() -> int:
    """Minimal check of parsing and URL normalization — no network, no DB."""
    cfg = {"feeds": {"feeds": [{"name": "A", "url": "https://a/feed"},
                               {"name": "B", "url": "https://b/feed/", "topic": "t"}]},
           "sources": {"bw_db": "/nonexistent.db"}}
    w = wanted(cfg)
    assert [x["url"] for x in w] == ["https://a/feed", "https://b/feed/"], w
    assert w[0]["name"] == "A" and w[1]["topic"] == "t", w
    assert wanted({"feeds": {"feeds": [{"name": "no-url"}]}}) == [], "запис без url має бути відкинутий"
    assert wanted({"feeds": {"feeds": ["https://a/feed"]}}) == [], "рядковий елемент не мапа фіда"
    assert wanted({"feeds": {"feeds": "https://x/feed"}}) == [], "рядок у feeds.feeds не список фідів"
    # a feed differing only by a trailing slash must not count as new
    have = {"https://b/feed": "B"}
    todo = [x for x in w if x["url"].rstrip("/") not in have]
    assert [x["name"] for x in todo] == ["A"], f"трейлінговий слеш дав фальшивий новий фід: {todo}"
    # nonexistent bw_bin: `sync --apply` returns 1 with a message, not a traceback
    import contextlib
    import io
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        cfg2 = {"sources": {"adapter": "blogwatcher", "bw_bin": "/nonexistent-bw",
                            "bw_db": f"{td}/none.db"},
                "feeds": {"feeds": [{"name": "A", "url": "https://a/feed"}]}}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = sync(Path(td), cfg2, apply=True)
        assert rc == 1 and "Traceback" not in buf.getvalue() \
            and "не знайдено" in buf.getvalue(), (rc, buf.getvalue())
    print("feeds: selftest ok")
    return 0


def main(argv=None) -> int:
    ncfg.safe_stdio()
    ap = argparse.ArgumentParser(description="Фіди читача з конфігу скіла")
    ap.add_argument("cmd", choices=["list", "sync", "fingerprint", "selftest"], nargs="?", default="list")
    ap.add_argument("--home")
    ap.add_argument("--apply", action="store_true", help="справді додати фіди в читач")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])
    if args.cmd == "selftest":
        return selftest()
    home = home_dir(args.home)
    cfg = load(home)
    if ncfg.LOAD_ERRORS:
        for m in ncfg.LOAD_ERRORS:
            print(f"feeds: конфіг невалідний — {m}", file=sys.stderr)
        return 2
    errs = ncfg.validate(cfg)
    if errs:
        for m in errs:
            print(f"feeds: конфіг невалідний — {m}", file=sys.stderr)
        return 2
    if args.cmd == "fingerprint":
        try:
            print(fingerprint(home, cfg))
        except ValueError as e:
            print(f"feeds: {e}", file=sys.stderr)
            return 2
        return 0
    if args.cmd == "list":
        have, want = tracked(db_path(cfg)), wanted(cfg)
        if not want:
            raw_feeds = cfg.get("_feeds_raw")
            if not isinstance(raw_feeds, dict) or "feeds" not in raw_feeds:
                print("feeds: у config.yaml немає блоку `feeds.feeds` — нічого синхронізувати")
            elif raw_feeds.get("feeds") == []:
                print("feeds: `feeds.feeds` порожній — жодного фіда; додай {name, url, topic} "
                      "(references/setup-details.md §12)")
            else:
                print("feeds: `feeds.feeds` без валідних записів {name, url} — нічого синхронізувати")
        for w in want:
            mark = "✓" if w["url"].rstrip("/") in have else "·"
            print(f" {mark} {w['name']:26s} {w['url']}" + (f"   [{w['topic']}]" if w["topic"] else ""))
        print(f"feeds: {sum(1 for w in want if w['url'].rstrip('/') in have)}/{len(want)} у читачі, "
              f"усього стрічок {len({v for v in have.values()})}")
        return 0
    return sync(home, cfg, args.apply)


if __name__ == "__main__":
    sys.exit(main())
