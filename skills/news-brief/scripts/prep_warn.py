"""prep_warn.py — profile/language warnings for prep.py."""
from __future__ import annotations

import sys
from pathlib import Path

from news_config import _labels_missing


def read_profile(p: Path) -> tuple:
    """(text, note): note — why the profile is empty (missing / unreadable).

    Only the file inside the data directory is ever read; no other directory is consulted.
    """
    if not p.exists():
        return "", f"{p} відсутній"
    try:
        return p.read_text(encoding="utf-8"), ""
    except Exception as e:  # noqa: BLE001
        return "", f"{p} не читається ({type(e).__name__}: {e})"


def language_warnings(cfg: dict) -> None:
    """Warn when language != uk but quota patterns / labels are still the uk example."""
    lang = str(cfg.get("language") or "")
    if not lang or lang.lower().startswith("uk"):
        return
    cyr = [f"quotas.{n}.pattern" for n, q in (cfg.get("quotas") or {}).items()
           if isinstance(q, dict) and any(
               any("а" <= ch.lower() <= "я" or ch.lower() in "іїєґ" for ch in str(p))
               for p in (q.get("pattern") or []))]
    if cyr:
        print(f"prep: warning — language={lang}, але {', '.join(cyr)} містять "
              f"кирилицю: квоти не зматчать англомовні заголовки й працюватимуть "
              f"мовчки вхолосту. Переклади pattern під мову своїх стрічок",
              file=sys.stderr)
    raw_labels = cfg.get("_labels_raw")
    if not isinstance(raw_labels, dict):
        print(f"prep: warning — language={lang}, але `labels` не задано: усі видимі "
              f"рядки лишаться українськими з прикладу (references/setup-config.md §5)",
              file=sys.stderr)
    else:
        missing = _labels_missing(raw_labels)
        if missing:
            print(f"prep: warning — language={lang}, але labels без ключів: "
                  f"{', '.join(missing)} — вони лишаться українськими з прикладу "
                  f"(references/setup-config.md §5)", file=sys.stderr)
