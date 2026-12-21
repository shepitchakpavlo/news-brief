"""finish_mark.py — per-article `read <id>` marking of input articles cited in the brief.

No bulk `read-all` is ever issued. Only ids from `cache/input_<day>.json` whose URL is
cited in the archived brief AND still unread (checked on one DB handle) are marked; a
failed `read` does not stop the remaining ids.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import news_config as ncfg


def cited_ids(home: Path, day: str, text: str, src: dict, explicit: bool):
    """Return (ids, reason): ids of input articles cited in the brief, or (None, skip reason).

    Only articles whose URL appears in the archived brief are eligible — never the queue.
    """
    if not explicit:
        return None, ("`sources.adapter` не задано явно в config.yaml — читач за дефолтом "
                      "не позначається (read-only до явної згоди)")
    ad = str(src.get("adapter") or "").strip().lower()
    if ad != "blogwatcher":
        return None, (f"адаптер `{ad}` — не blogwatcher; черга читача цим прогоном не керується")
    inp = home / "cache" / f"input_{day}.json"
    try:
        data = json.loads(inp.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None, f"немає входу {inp} — немає з чим звірити архів"
    if not any(l.lstrip().startswith(("- ", "* ")) for l in text.splitlines()):
        return None, "в архіві немає пунктів — позначати прочитаним нічого"
    articles = [a for a in (data.get("articles") or []) if isinstance(a, dict)] \
        if isinstance(data, dict) else []
    urls = {str(a.get("url") or "").strip() for a in articles} - {""}
    if not urls:
        return None, "у вході немає URL статей — немає з чим звірити архів"
    for a in articles:
        i = a.get("id")
        if not isinstance(i, int) or isinstance(i, bool):
            return None, ("у вході статті без цілого id (старий формат входу) — "
                          "нічого не позначено")
    ids = sorted({a["id"] for a in articles
                  if str(a.get("url") or "").strip() in text and str(a.get("url") or "").strip()})
    if not ids:
        return None, ("архів не цитує жодного URL статті входу — схоже, це не дайджест "
                      "цього прогону; нічого не позначено")
    return ids, None


def mark(home: Path, day: str, text: str, src: dict, explicit: bool, bw, db: Path) -> int:
    """Mark cited input articles read one `read <id>` at a time; returns exit code 0/1."""
    ids, reason = cited_ids(home, day, text, src, explicit)
    if reason:
        print(f"read пропущено: {reason}", file=sys.stderr)
        return 0
    if not bw:
        print(f"finish: bw не знайдено ({src.get('bw_bin') or 'blogwatcher-cli у PATH'}) — "
              f"нічого не позначено", file=sys.stderr)
        return 1
    try:                                  # re-verify on one DB handle that ids are unread
        con = ncfg.sqlite_ro(db)
        try:
            q = ",".join("?" * len(ids))
            unread = {r[0] for r in con.execute(
                f"SELECT id FROM articles WHERE COALESCE(is_read, 0) = 0 AND id IN ({q})", ids)}
        finally:
            con.close()
    except Exception as e:  # noqa: BLE001
        print(f"read пропущено: не прочитати набір непрочитаних ({db}): {e}", file=sys.stderr)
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
