#!/usr/bin/env python3
"""prep.py — deterministic pre-step: scan + unread articles → cache/input_<date>.json.

1) `bw scan` when sources.adapter is explicitly blogwatcher,
2) read UNREAD articles from the reader SQLite DB (read-only, `mode=ro`),
3) include interests.md + feedback.md, write the input JSON (never overwrites).

Exit: 0 ok; 1 DB/input failure; 2 usage/config error / missing config / input exists.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from news_config import (  # noqa: E402,F401
    ADAPTERS, ARBITERS, DEFAULT_HOME, DELIVERY_TARGETS, DEFAULTS, EXAMPLE, KNOWN_TOP,
    LABEL_KEYS, LEGACY_DIR, LEGACY_FILES, LOAD_ERRORS, QUOTA_NAMES, _date_ok, _is_int,
    _labels_missing, _placeholder_fields, _quota_seed, deep_merge, defaults_from_example,
    home_dir, load_config, safe_stdio, sqlite_ro, valid_day, validate, validate_quotas,
)
from prep_input import build_payload, fetch_unread, print_config, write_input  # noqa: E402
from prep_warn import language_warnings, legacy_note, read_profile  # noqa: E402
from prep_scan import scan_step  # noqa: E402
from reader_bin import resolve_reader_bin  # noqa: E402


def main(argv=None) -> int:
    safe_stdio()
    ap = argparse.ArgumentParser(
        description="Зібрати вхід дайджесту: bw scan + непрочитані статті → cache/input_<date>.json")
    ap.add_argument("--home", help="каталог даних (дефолт $NEWS_DIGEST_HOME або ~/.hermes/news-digest)")
    ap.add_argument("--date", help="дата у імені файлу (YYYY-MM-DD, дефолт сьогодні)")
    ap.add_argument("--no-scan", action="store_true", help="не запускати `bw scan`")
    ap.add_argument("--print-config", action="store_true", help="надрукувати розв'язаний конфіг і вийти")
    ap.add_argument("--force-defaults", action="store_true",
                    help="працювати без config.yaml на дефолтах (лише для тестів)")
    args = ap.parse_args(argv)
    if args.date is not None and not valid_day(args.date):
        print(f"prep: --date має бути YYYY-MM-DD (отримано {args.date!r})", file=sys.stderr)
        return 2

    home = home_dir(args.home)
    if not (home / "config.yaml").exists() and not args.force_defaults:
        print(f"prep: конфіг {home / 'config.yaml'} відсутній — потрібен init: створи config.yaml "
              f"з assets/config.example.yaml (references/setup.md §4).\n"
              f"prep: нічого не прочитано, стан не змінено. Для тестів — --force-defaults",
              file=sys.stderr)
        note = legacy_note(home)
        if note:
            print(note, file=sys.stderr)
        return 2
    cfg = load_config(home)
    if LOAD_ERRORS:
        for m in LOAD_ERRORS:
            print(f"prep: конфіг невалідний — {m}", file=sys.stderr)
        print("prep: нічого не прочитано, стан не змінено", file=sys.stderr)
        return 2
    errs = validate(cfg)
    if errs:
        for m in errs:
            print(f"prep: конфіг невалідний — {m}", file=sys.stderr)
        print("prep: виправ config.yaml (references/setup.md §5); нічого не прочитано, "
              "стан не змінено", file=sys.stderr)
        return 2
    src = cfg["sources"]
    language_warnings(cfg)
    db = Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()
    adapter = str(src.get("adapter") or "blogwatcher").lower()
    if adapter == "blogwatcher" and not (cfg.get("feeds") or {}).get("feeds"):
        print("prep: warning — `feeds.feeds` порожній: читач не має жодної стрічки, "
              "digest буде порожній (додай фіди, references/setup.md §12)", file=sys.stderr)
    out_dir = home / "cache"
    # resolve the reader only when it really is the source: with adapter none the path is
    # not needed and must not leak into the payload/output; binary is validated as executable.
    bw = resolve_reader_bin(str(src.get("bw_bin") or "")) if adapter == "blogwatcher" else None
    cfg["sources"]["bw_bin"] = str(bw) if bw else ""
    legacy = home.expanduser().resolve() == Path(DEFAULT_HOME).expanduser().resolve()
    if legacy:
        for key, name in LEGACY_FILES.items():
            own, old = home / f"{key}.md", Path(LEGACY_DIR, name).expanduser()
            if own.exists() and old.exists():
                print(f"prep: warning — {own} перекриває легасі {old}; якщо це шаблон, "
                      f"а не твій профіль, перепиши його з легасі-файлу (references/setup.md §8)",
                      file=sys.stderr)
    if args.print_config:
        print_config(cfg)
        return 0
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"prep: каталог {out_dir} недоступний: {e}", file=sys.stderr)
        return 2
    day = args.date or date.today().isoformat()
    out = out_dir / f"input_{day}.json"
    if out.exists():
        # Overwriting an input a digest may already have been built from would let the
        # read check match a different set than the delivered brief.
        print(f"prep: {out} уже існує — не перезаписую (щоб read не з'їв статті, яких "
              f"немає в доставленому дайджесті); прибери старий вхід або передай інший "
              f"--date (references/setup.md §6)", file=sys.stderr)
        return 2
    adapter_explicit = bool(cfg.pop("_adapter_explicit", False))
    scan_note = scan_step(args, adapter, adapter_explicit, bw, db, home, cfg)

    articles = []
    if adapter == "blogwatcher" and not adapter_explicit:
        print(f"prep: warning — `sources` не задано, тому читається дефолтна БД {db}. "
              f"Якщо це не твій читач — впиши `sources.adapter: none` (references/setup.md §5)",
              file=sys.stderr)
    if adapter == "blogwatcher":
        try:
            articles = fetch_unread(db)
        except Exception as e:  # noqa: BLE001
            print(f"prep: ПОМИЛКА читання БД blogwatcher ({db}): {e}", file=sys.stderr)
            return 1
    else:
        print(f"prep: адаптер `{adapter}` — статті з БД не читаються "
              f"(вхід збирається вручну: RSS/посилання)", file=sys.stderr)
    for k in [k for k in cfg if k.startswith("_")]:
        cfg.pop(k)                      # service keys never reach the payload
    interests, i_note = read_profile(home / "interests.md",
                                     f"{LEGACY_DIR}/news-interests.md" if legacy else "")
    feedback, f_note = read_profile(home / "feedback.md",
                                    f"{LEGACY_DIR}/news-feedback.md" if legacy else "")
    for _note in (i_note, f_note):
        if _note:
            print(f"prep: warning — профіль: {_note} — digest будується без нього "
                  f"(запусти init або створи файл, references/setup.md §4)", file=sys.stderr)
    payload = build_payload(cfg, home, articles, interests, feedback)
    try:
        write_input(out_dir, day, payload)
    except OSError as e:
        print(f"prep: не вдалося записати {out}: {e}", file=sys.stderr)
        return 2
    by_blog = {}
    for a in articles:
        by_blog[a["blog"]] = by_blog.get(a["blog"], 0) + 1
    print(f"news-prep: {scan_note}")
    print(f"news-prep: непрочитаних {len(articles)} з {len(by_blog)} стрічок")
    print(f"news-prep: → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
