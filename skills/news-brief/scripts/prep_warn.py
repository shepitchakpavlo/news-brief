"""prep_warn.py — profile/language/legacy warnings for prep.py."""
from __future__ import annotations

import sys
from pathlib import Path

from news_config import DEFAULT_HOME, LEGACY_DIR, LEGACY_FILES, _labels_missing


def legacy_note(home: Path) -> str:
    """Hint if a pre-v3 profile sits in the default Hermes dir; explicit home is isolated."""
    if home.expanduser().resolve() != Path(DEFAULT_HOME).expanduser().resolve():
        return ""
    hits = [f"{LEGACY_DIR}/{n}" for n in LEGACY_FILES.values()
            if Path(LEGACY_DIR, n).expanduser().exists()]
    if not hits:
        return ""
    return (f"prep: знайдено старий профіль {', '.join(hits)} — ЯКЩО ЦЕ ТВІЙ попередній профіль, "
            f"імпортуй його (cp), а не шаблон із assets/; якщо ти тут уперше — профіль не твій, "
            f"бери шаблон (references/setup.md §4, setup-details.md §8)")


def legacy_shadow_warnings(home: Path) -> bool:
    """Warn when a default-home profile shadows a legacy ~/.hermes file; True for default home."""
    legacy = home.expanduser().resolve() == Path(DEFAULT_HOME).expanduser().resolve()
    if legacy:
        for key, name in LEGACY_FILES.items():
            own, old = home / f"{key}.md", Path(LEGACY_DIR, name).expanduser()
            if own.exists() and old.exists():
                print(f"prep: warning — {own} перекриває легасі {old}; якщо це шаблон, "
                      f"а не твій профіль, перепиши його з легасі-файлу (references/setup-details.md §8)",
                      file=sys.stderr)
    return legacy


def read_profile(p: Path, legacy: str = "") -> tuple:
    """(text, note): note — why the profile is empty (missing / unreadable)."""
    for cand in (p, Path(legacy).expanduser() if legacy else None):
        if cand and cand.exists():
            try:
                return cand.read_text(encoding="utf-8"), ""
            except Exception as e:  # noqa: BLE001
                return "", f"{cand} не читається ({type(e).__name__}: {e})"
    return "", f"{p} відсутній"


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
