"""prep_input.py — reader DB access and input JSON assembly for prep.py.

Reads unread articles from the reader's SQLite DB (read-only, mode=ro) and writes
`cache/input_<date>.json`; resolves the reader binary to a validated executable path.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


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


def read_text(p: Path) -> str:
    """A file from the data directory; empty string when missing or unreadable."""
    if not p.exists():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""


def fetch_unread(db: Path) -> list[dict]:
    """Unread articles from the reader DB, opened read-only (`mode=ro`)."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT a.id, a.title, a.url, a.published_date, a.categories, b.name AS blog "
        "FROM articles a JOIN blogs b ON b.id = a.blog_id "
        "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date DESC").fetchall()
    return [{"id": r["id"], "blog": r["blog"], "category": "", "title": r["title"],
             "url": r["url"], "published": str(r["published_date"] or "")[:10],
             "tags": (r["categories"] + " ") if r["categories"] else ""}
            for r in rows]


def build_payload(cfg: dict, home: Path, articles: list[dict]) -> dict:
    """The input JSON object for cache/input_<date>.json."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "unread_count": len(articles),
        "articles": articles,
        "interests": read_text(home / "interests.md"),
        "feedback": read_text(home / "feedback.md"),
        "config": cfg,
    }


def write_input(out_dir: Path, day: str, payload: dict) -> Path:
    """Write cache/input_<day>.json and return its path."""
    out = out_dir / f"input_{day}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def print_config(cfg: dict, home_warn: bool = False) -> None:
    """Print the resolved config as JSON (service keys stripped); warn if sources is unset."""
    explicit = bool(cfg.get("_adapter_explicit"))   # before cleaning the service keys
    raw_src = cfg.get("_raw_sources") or {}
    for k in [k for k in cfg if k.startswith("_")]:
        cfg.pop(k)                      # service keys are not part of the schema
    src = cfg.get("sources") or {}
    adapter = str(src.get("adapter") or "blogwatcher").lower()
    cfg["_resolved"] = {
        "db": str(Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()),
        "db_is_default": not raw_src.get("bw_db"),
        "adapter_explicit": explicit,
    }
    print(json.dumps(cfg, ensure_ascii=False, indent=2))
    if adapter == "blogwatcher" and not cfg["_resolved"]["adapter_explicit"]:
        print(f"prep: warning — `sources` is not set: the default DB will be read "
              f"{cfg['_resolved']['db']}. If that is not your reader — `sources.adapter: none`",
              file=sys.stderr)
