#!/usr/bin/env python3
"""finish.py — deterministic post-step of the digest (ported version).

Archives the finished markdown digest and marks ONLY the briefed articles read, by id.

  python3 finish.py --file digest.md
  cat digest.md | python3 finish.py --stdin
  python3 finish.py --file digest.md --no-read-all   # archive without marking anything read

Actions: copy to $NEWS_DIGEST_HOME/cache/YYYY-MM-DD.md → for each article id from
`cache/input_<date>.json` whose URL is cited in the archive: `bw --db DB read <id>`.
No queue-wide mark is ever issued; articles that arrived after prep are never touched.

Guard before marking: if the adapter is not blogwatcher, there is no `cache/input_<date>.json`
input, the archive has no `- ` items, the input carries no article URLs, the archive cites none
of those URLs, the input has articles without an integer `id` (older input format), or the
reader DB cannot be queried for the still-unread set — the archive is written and marking is
deliberately skipped with a reason line on stderr. Before calling `read`, the cited ids are
re-checked on one DB handle: only ids still `is_read=0` are passed to `bw read <id>`; the rest
are counted as skipped.

Exit 0 — archive written (articles marked read, or marking deliberately skipped);
1 — no `bw` or a `read` command failed (other ids are still attempted);
2 — no input/empty text/data directory unavailable (no archive);
3 — the input is stale (no archive, nothing marked read).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from reader_env import env_home

try:  # PyYAML is optional: without it — the default path to bw
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_HOME = "~/.hermes/news-digest"


def home_dir(override: str = None) -> Path:
    raw = override or env_home() or DEFAULT_HOME
    return Path(raw).expanduser()


def cfg_scalar(home: Path, key: str, default):
    """A scalar from config.yaml with a default; a broken or missing config → default."""
    f = home / "config.yaml"
    if yaml is None or not f.exists():
        return default
    try:
        v = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get(key)
    except Exception:  # noqa: BLE001
        return default
    return default if v is None else v


def stale_reason(home: Path, day: str, hours) -> str:
    """Empty if the input is fresh; otherwise why the archive and marking read are forbidden.

    The SKILL promises: a stale input is not archived and nothing is marked read. Without this
    check, old articles vanished from the queue without ever reaching a digest.
    """
    inp = home / "cache" / f"input_{day}.json"
    try:
        data = json.loads(inp.read_text(encoding="utf-8"))
        gen = datetime.fromisoformat(str(data.get("generated_at")))
    except Exception:  # noqa: BLE001
        return ""                          # no input — not about freshness
    if gen.tzinfo is None:
        gen = gen.replace(tzinfo=timezone.utc)
    age_h = (datetime.now(timezone.utc) - gen).total_seconds() / 3600
    if age_h <= float(hours):
        return ""
    return (f"input is stale: {age_h:.1f} h > freshness_hours={hours} "
            f"(generated_at {gen.isoformat()})")


def sources(home: Path):
    """`sources` from config.yaml.

    `{}` — the file is missing (defaults apply). `None` — the file exists but cannot be read
    (broken config or missing PyYAML): an error, not "no adapter", so marking read is blocked.
    """
    cfg_file = home / "config.yaml"
    if not cfg_file.exists():
        return {}
    if yaml is None:
        print("finish: PyYAML required to read config.yaml (python3 -m pip install pyyaml) "
              "— marking read blocked", file=sys.stderr)
        return None
    try:
        src = (yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}).get("sources")
    except Exception as e:  # noqa: BLE001
        print(f"finish: cannot read config ({type(e).__name__}) — marking read blocked",
              file=sys.stderr)
        return None
    return src if isinstance(src, dict) else {}   # no block — defaults, not a "broken config"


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


def cited_ids(home: Path, day: str, text: str, src: dict):
    """Return (ids, reason): ids of input articles cited in the brief, or (None, skip reason).

    Only articles whose URL appears in the archived brief are eligible — never the whole queue.
    """
    ad = str(src.get("adapter") or "blogwatcher").strip().lower()   # the default as in prep.py
    if ad != "blogwatcher":
        return None, f"adapter `{ad}` is not blogwatcher; this run does not manage the reader queue"
    inp = home / "cache" / f"input_{day}.json"
    try:
        data = json.loads(inp.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None, f"no input {inp} — nothing to reconcile the archive against"
    if not any(l.lstrip().startswith(("- ", "* ")) for l in text.splitlines()):
        return None, "the archive has no items — nothing to mark read"
    articles = [a for a in (data.get("articles") or []) if isinstance(a, dict)] \
        if isinstance(data, dict) else []
    urls = {str(a.get("url") or "").strip() for a in articles} - {""}
    if not urls:
        return None, "input has no article URLs — nothing to reconcile the archive against"
    for a in articles:
        i = a.get("id")
        if not isinstance(i, int) or isinstance(i, bool):
            return None, "input has articles without an integer id (older input format) — nothing marked read"
    ids = sorted({a["id"] for a in articles
                  if str(a.get("url") or "").strip() in text and str(a.get("url") or "").strip()})
    if not ids:
        return None, ("the archive cites none of the input's article URLs — it does not look like "
                      "this run's brief; nothing marked read")
    return ids, None


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Archive the digest into $NEWS_DIGEST_HOME/cache and mark the briefed "
                    "articles read (by input id).")
    ap.add_argument("--file", help="path to the markdown file with the digest")
    ap.add_argument("--stdin", action="store_true", help="read the digest from stdin")
    ap.add_argument("--no-read-all", action="store_true",
                    help="archive only; do not mark any article read")
    ap.add_argument("--home", help="data directory (default $NEWS_DIGEST_HOME or ~/.hermes/news-digest)")
    ap.add_argument("--date", help="archive name (YYYY-MM-DD, default today)")
    ap.add_argument("--print-config", action="store_true", help="print the resolved paths and exit")
    args = ap.parse_args()

    home = home_dir(args.home)
    arch = home / "cache"
    src = sources(home)
    broken_cfg = src is None          # the file exists but does not parse: we do not apply defaults
    src = {} if broken_cfg else src
    bw = resolve_reader_bin(str(src.get("bw_bin") or ""))
    db = Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()

    if args.print_config:
        print(json.dumps({"home": str(home), "archive_dir": str(arch),
                          "adapter": str(src.get("adapter") or ""),
                          "config_broken": broken_cfg,
                          "bw_bin": str(bw) if bw else None,
                          "bw_db": str(db),
                          "freshness_hours": cfg_scalar(home, "freshness_hours", 12)},
                         ensure_ascii=False, indent=2))
        return 2 if broken_cfg else 0

    if args.stdin:
        text = sys.stdin.read()
    elif args.file:
        try:
            text = Path(args.file).expanduser().read_text(encoding="utf-8")
        except OSError as e:
            print(f"finish: cannot read {args.file}: {e}", file=sys.stderr)
            return 2
    else:
        print("finish: need --file PATH or --stdin", file=sys.stderr)
        return 2
    if not text.strip():
        print("finish: digest is empty — nothing to archive", file=sys.stderr)
        return 2

    day = args.date or date.today().isoformat()
    stale = stale_reason(home, day, cfg_scalar(home, "freshness_hours", 12))
    if stale:
        print(f"finish: {stale} — archive not written, nothing marked read "
              f"(SKILL: a stale input is not archived)", file=sys.stderr)
        return 3                       # 3 ≠ 0: cron/watchdog must see that the digest was not delivered
    try:
        arch.mkdir(parents=True, exist_ok=True)
        dst = arch / f"{day}.md"
        if dst.exists():                   # do not overwrite a delivered archive: a second run that day
            dst = arch / f"{day}-{datetime.now().strftime('%H%M%S')}.md"
        dst.write_text(text, encoding="utf-8")
    except OSError as e:
        print(f"finish: archive not written ({arch}): {e}", file=sys.stderr)
        return 2
    print(f"archive: {dst} ({len(text)} chars)")

    if args.no_read_all:
        return 0
    if broken_cfg:
        print("read skipped: config.yaml cannot be read (invalid or PyYAML missing) — "
              "defaults not applied", file=sys.stderr)
        return 0
    ids, reason = cited_ids(home, day, text, src)
    if reason:
        print(f"read skipped: {reason}", file=sys.stderr)
        return 0
    if not bw:
        print(f"finish: bw not found or not executable ({src.get('bw_bin') or 'blogwatcher-cli on PATH'})"
              f" — nothing marked read", file=sys.stderr)
        return 1
    try:                                  # re-verify on one DB handle that the ids are still unread
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            q = ",".join("?" * len(ids))
            unread = {r[0] for r in con.execute(
                f"SELECT id FROM articles WHERE is_read=0 AND id IN ({q})", ids)}
        finally:
            con.close()
    except Exception as e:  # noqa: BLE001
        print(f"read skipped: cannot read the unread set ({db}): {e}", file=sys.stderr)
        return 0

    marked = failed = 0
    skipped = sum(1 for i in ids if i not in unread)
    for i in ids:
        if i not in unread:
            continue
        try:                              # argv list, no shell; bw is a validated path
            r = subprocess.run([str(bw), "--db", str(db), "read", str(i)],
                               capture_output=True, text=True, timeout=60, shell=False)
            if r.returncode == 0:
                marked += 1
            else:
                failed += 1
                tail = ((r.stderr or r.stdout or "").strip().splitlines() or [""])[-1]
                print(f"finish: read {i} failed (exit {r.returncode})"
                      + (f" · {tail[:100]}" if tail else ""), file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"finish: read {i} error {type(e).__name__}: {e}", file=sys.stderr)
    print(f"read: {marked} marked, {skipped} skipped (already read or gone), {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
