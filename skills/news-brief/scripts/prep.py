#!/usr/bin/env python3
"""prep.py — build the digest input: reader DB → cache/input_<date>.json.

1) `bw scan` when adapter is blogwatcher and configured explicitly,
2) read unread articles from the reader SQLite DB (read-only),
3) include interests.md + feedback.md, write the input JSON.

Data dir: $NEWS_DIGEST_HOME (default ~/.hermes/news-digest). Config: config.yaml there;
missing → exit 2 (init needed); unreadable/invalid config or missing PyYAML → exit 2.
Exit: 0 ok; 1 DB/input failure; 2 usage/config error.

Helpers: prep_config.py (load/merge), prep_validate.py (validation), prep_input.py
(reader DB + input JSON).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from prep_config import LOAD_ERRORS, home_dir, load_config  # noqa: E402
from prep_input import (build_payload, fetch_unread, print_config,  # noqa: E402
                        resolve_reader_bin, write_input)
from prep_validate import validate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Assemble the digest input: bw scan + unread articles → cache/input_<date>.json")
    ap.add_argument("--home", help="data directory (default $NEWS_DIGEST_HOME or ~/.hermes/news-digest)")
    ap.add_argument("--date", help="date in the file name (YYYY-MM-DD, default today)")
    ap.add_argument("--no-scan", action="store_true", help="do not run `bw scan`")
    ap.add_argument("--print-config", action="store_true", help="print the resolved config and exit")
    ap.add_argument("--force-defaults", action="store_true",
                    help="work without config.yaml on defaults (tests only)")
    args = ap.parse_args()

    home = home_dir(args.home)
    if not (home / "config.yaml").exists() and not args.force_defaults:
        print(f"prep: config {home / 'config.yaml'} is missing — init needed: create config.yaml "
              f"from assets/config.example.yaml (references/setup.md §4).\n"
              f"prep: nothing read, state unchanged. For tests — --force-defaults",
              file=sys.stderr)
        return 2
    cfg = load_config(home)
    if cfg is None:                     # PyYAML unavailable while config.yaml exists
        return 2
    if LOAD_ERRORS:
        for m in LOAD_ERRORS:
            print(f"prep: invalid config — {m}", file=sys.stderr)
        print("prep: nothing read, state unchanged", file=sys.stderr)
        return 2
    errs = validate(cfg)
    if errs:
        for m in errs:
            print(f"prep: invalid config — {m}", file=sys.stderr)
        print("prep: fix config.yaml (references/setup.md §5); nothing read, "
              "state unchanged", file=sys.stderr)
        return 2
    src = cfg["sources"]
    lang = str(cfg.get("language") or "")
    if lang and not lang.lower().startswith("uk"):
        cyr = [f"quotas.{n}.pattern" for n, q in (cfg.get("quotas") or {}).items()
               if isinstance(q, dict) and any(
                   any("\u0430" <= ch.lower() <= "\u044f" or ch.lower() in "\u0456\u0457\u0454\u0491" for ch in str(p))
                   for p in (q.get("pattern") or []))]
        if cyr:
            print(f"prep: warning — language={lang}, but {', '.join(cyr)} contain "
                  f"Cyrillic: the quotas will not match English-language headlines and will run "
                  f"silently idle. Translate the pattern to the language of your feeds",
                  file=sys.stderr)
    db = Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()
    adapter = str(src.get("adapter") or "blogwatcher").lower()
    out_dir = home / "cache"
    # resolve the reader only when it really is the source: with adapter none the path is not needed
    # and must not leak into the payload/output
    bw = resolve_reader_bin(str(src.get("bw_bin") or "")) if adapter == "blogwatcher" else None
    if adapter == "blogwatcher" and bw is None:
        raw_bw = str(src.get("bw_bin") or "").strip()
        print(f"prep: reader binary {raw_bw or 'blogwatcher-cli'} is not an existing executable "
              f"file — set sources.bw_bin to one or install blogwatcher-cli; "
              f"nothing read, state unchanged", file=sys.stderr)
        return 2
    cfg["sources"]["bw_bin"] = str(bw) if bw else ""

    if args.print_config:
        print_config(cfg)
        return 0

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"prep: directory {out_dir} is unavailable: {e}", file=sys.stderr)
        return 2

    scan_note = "scan: skipped"
    adapter_explicit = bool(cfg.pop("_adapter_explicit", False))
    # Feeds are derived from topics: if interests.md or the feeds block changed — add
    # the missing feeds to the reader BEFORE scan, so new feeds land in this same run.
    if not args.no_scan:
        try:
            import feeds as feeds_mod  # noqa: PLC0415
            feeds_mod.auto_sync(home, cfg)
        except Exception as e:  # noqa: BLE001
            print(f"prep: warning — feed sync failed ({type(e).__name__}: {e}) "
                  f"`python3 scripts/feeds.py sync --apply` manually", file=sys.stderr)
    if adapter == "blogwatcher" and not args.no_scan and not adapter_explicit:
        scan_note = ("scan: skipped (sources.adapter is not set explicitly — add it to "
                     "config.yaml to allow scan)")
    elif adapter == "blogwatcher" and not args.no_scan:
        if bw:                       # validated absolute executable path (argv list, no shell)
            try:
                r = subprocess.run([str(bw), "--db", str(db), "scan"],
                                   capture_output=True, text=True, timeout=300, shell=False)
                tail = (r.stdout or "").strip().splitlines()
                scan_note = f"scan: exit {r.returncode}" + (f" · {tail[-1][:90]}" if tail else "")
                if r.returncode != 0:
                    print(f"prep: warning — scan exited with code {r.returncode}: "
                          f"the input holds stale data, new articles were not pulled",
                          file=sys.stderr)
            except Exception as e:  # noqa: BLE001
                scan_note = f"scan: error {type(e).__name__}"
        else:
            scan_note = f"scan: skipped (no {bw or 'blogwatcher-cli on PATH'})"

    articles = []
    if adapter == "blogwatcher" and not adapter_explicit:
        print(f"prep: warning — `sources` is not set, so the default DB {db} is read. "
              f"If that is not your reader — write `sources.adapter: none` (references/setup.md §5)",
              file=sys.stderr)
    if adapter == "blogwatcher":
        try:
            articles = fetch_unread(db)
        except Exception as e:  # noqa: BLE001
            print(f"prep: ERROR reading the blogwatcher DB ({db}): {e}", file=sys.stderr)
            return 1
    else:
        print(f"prep: adapter `{adapter}` — articles are not read from the DB "
              f"(the input is assembled by hand: RSS/links)", file=sys.stderr)

    day = args.date or date.today().isoformat()
    out = write_input(out_dir, day, build_payload(cfg, home, articles))

    by_blog = {}
    for a in articles:
        by_blog[a["blog"]] = by_blog.get(a["blog"], 0) + 1
    print(f"news-prep: {scan_note}")
    print(f"news-prep: unread {len(articles)} from {len(by_blog)} feeds")
    print(f"news-prep: → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
