"""prep_input.py — reader DB access, input JSON assembly, --print-config for prep.py."""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from news_util import sqlite_ro


def read_text(p: Path) -> str:
    """A file from the data directory; empty string when missing or unreadable."""
    if not p.exists():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""


def fetch_unread(db: Path) -> list[dict]:
    """Unread articles from the reader DB, opened read-only (`mode=ro`).

    LEFT JOIN so orphan rows count exactly as in finish.py's unread predicate;
    `id` is carried through for per-article `read <id>` marking.
    """
    con = sqlite_ro(db)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT a.id, a.title, a.url, a.published_date, a.categories, b.name AS blog "
            "FROM articles a LEFT JOIN blogs b ON b.id = a.blog_id "
            "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date DESC").fetchall()
    finally:
        con.close()
    return [{"id": r["id"], "blog": r["blog"] or "", "category": "", "title": r["title"],
             "url": r["url"], "published": str(r["published_date"] or "")[:10],
             "tags": (r["categories"] + " ") if r["categories"] else ""}
            for r in rows]


def build_payload(cfg: dict, home: Path, articles: list[dict], interests=None,
                  feedback=None) -> dict:
    """The input JSON object for cache/input_<date>.json."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "unread_count": len(articles),
        "articles": articles,
        "interests": read_text(home / "interests.md") if interests is None else interests,
        "feedback": read_text(home / "feedback.md") if feedback is None else feedback,
        "config": cfg,
    }


def write_input(out_dir: Path, day: str, payload: dict) -> Path:
    """Write cache/input_<day>.json exclusively (never overwrite an existing input)."""
    out = out_dir / f"input_{day}.json"
    with open(out, "x", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False, indent=1))
    return out


def print_config(cfg: dict) -> None:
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
        print(f"prep: warning — `sources` не задано: читатиметься дефолтна БД "
              f"{cfg['_resolved']['db']}. Якщо це не твій читач — `sources.adapter: none`",
              file=sys.stderr)
