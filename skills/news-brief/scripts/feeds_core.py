"""feeds_core.py — reader feed sync core (config vs reader diff, add-only)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import news_config as ncfg
from reader_bin import resolve_reader_bin

DEFAULT_DB = "~/.blogwatcher-cli/blogwatcher-cli.db"
STATE = "feeds_state.json"


def load(home: Path) -> dict:
    """Resolved config via the shared module; parse errors land in ncfg.LOAD_ERRORS (exit 2)."""
    return ncfg.load_config(home, prog="feeds")


def wanted(cfg: dict) -> list[dict]:
    """`feeds.feeds` — a list of {name, url, topic?}; url = the feed address."""
    feeds_cfg = cfg.get("feeds")
    raw = feeds_cfg.get("feeds") if isinstance(feeds_cfg, dict) else None
    if not isinstance(raw, list):        # a string here is not a feed list
        return []
    out = []
    for item in raw:
        if not isinstance(item, dict) or not item.get("url"):
            continue
        out.append({"name": str(item.get("name") or item["url"]).strip(),
                    "url": str(item["url"]).strip(),
                    "topic": str(item.get("topic") or "").strip()})
    return out


def db_path(cfg: dict) -> Path:
    src = cfg.get("sources") or {}
    return Path(str(src.get("bw_db") or DEFAULT_DB)).expanduser()


def bw_bin(cfg: dict) -> str | None:
    """Validated executable path for the reader binary, or None."""
    raw = str((cfg.get("sources") or {}).get("bw_bin") or "").strip()
    found = resolve_reader_bin(raw)
    return str(found) if found else None


def tracked(db: Path) -> dict[str, str]:
    """feed_url/url → name for already-tracked feeds."""
    if not db.exists():
        return {}
    try:
        con = ncfg.sqlite_ro(db)
        rows = con.execute("SELECT name, url, COALESCE(feed_url,'') FROM blogs").fetchall()
        con.close()
    except sqlite3.Error as e:
        print(f"feeds: БД не читається ({e})", file=sys.stderr)
        return {}
    out = {}
    for name, url, feed in rows:
        out[(feed or url).rstrip("/")] = name
        out[url.rstrip("/")] = name
    return out


def fingerprint(home: Path, cfg: dict) -> str:
    h = hashlib.sha256()
    f = home / "interests.md"
    try:
        raw = f.read_bytes() if f.exists() else b""
    except OSError as e:
        raise ValueError(f"профіль {f} не читається ({type(e).__name__}: {e})")
    h.update(raw)
    h.update(json.dumps(wanted(cfg), sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()[:16]


def sync(home: Path, cfg: dict, apply: bool) -> int:
    src = cfg.get("sources")
    if "_adapter_explicit" in cfg and not cfg.get("_adapter_explicit"):
        print("feeds: `sources.adapter` не задано явно — читач за дефолтом не використовується; "
              "впиши `sources.adapter: blogwatcher` (або `none`) у config.yaml", file=sys.stderr)
        return 2
    if not isinstance(src, dict):
        print("feeds: `sources` має бути мапою — виправ config.yaml (references/setup-config.md §5)",
              file=sys.stderr)
        return 2
    if str(src.get("adapter") or "").strip().lower() != "blogwatcher":
        print("feeds: adapter не blogwatcher — читача немає, фіди не додаються")
        return 0
    bw, db = bw_bin(cfg), db_path(cfg)
    have = tracked(db)
    todo = [w for w in wanted(cfg) if w["url"].rstrip("/") not in have]
    if not bw:
        print("feeds: blogwatcher-cli не знайдено — додати фіди нічим", file=sys.stderr)
        return 1
    if not todo:
        print(f"feeds: усі {len(wanted(cfg))} фідів уже в читачі")
        return 0
    for w in todo:
        print(f"feeds: + {w['name']} <{w['url']}>" + (f"  [{w['topic']}]" if w["topic"] else ""))
    if not apply:
        print("feeds: план вище; додати — з --apply")
        return 0
    failed = 0
    for w in todo:
        try:
            r = subprocess.run([bw, "--db", str(db), "add", w["name"], w["url"],
                                "--feed-url", w["url"]],
                               capture_output=True, text=True, timeout=120)
        except OSError as e:
            failed += 1
            print(f"feeds: ! {w['name']}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        if r.returncode != 0:
            failed += 1
            print(f"feeds: ! {w['name']}: {(r.stderr or r.stdout).strip()[:160]}", file=sys.stderr)
    print(f"feeds: додано {len(todo) - failed} з {len(todo)}")
    return 1 if failed else 0


def auto_sync(home: Path, cfg: dict) -> None:
    """Called from prep.py: sync only when the topics or the feed set changed."""
    if str(((cfg.get("sources") or {}).get("adapter") or "blogwatcher")).lower() != "blogwatcher":
        return                           # adapter none: no reader, no state written
    if not (cfg.get("feeds") or {}).get("auto_sync", True):
        return
    if not wanted(cfg):
        return                           # no feeds — nothing to sync, nothing to write
    state = home / "cache" / STATE
    fp = fingerprint(home, cfg)
    try:
        seen = json.loads(state.read_text(encoding="utf-8")).get("fingerprint")
    except Exception:  # noqa: BLE001
        seen = None
    if seen == fp:
        return
    print("feeds: теми або фіди змінились — синхронізую читач")
    rc = sync(home, cfg, apply=True)
    if rc == 0:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"fingerprint": fp}, indent=2) + "\n", encoding="utf-8")
