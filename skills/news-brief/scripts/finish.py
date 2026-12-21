#!/usr/bin/env python3
"""finish.py — deterministic post-step: archive the digest, mark cited articles read by id.

  python3 finish.py --file digest.md
  cat digest.md | python3 finish.py --stdin
  python3 finish.py --file digest.md --no-read-all   # archive only, mark nothing
  python3 finish.py --file topic.md --mode topic     # topic/urls: no freshness, never mark

Actions: copy to $NEWS_DIGEST_HOME/cache/YYYY-MM-DD.md (never overwrites an archive) →
for each article id from `cache/input_<date>.json` whose URL is cited in the archive:
one `bw --db DB read <id>` (never a queue-wide read). Order: deliver → archive → read → state.

Exit 0 — archive written (marked read, or marking deliberately skipped with a reason);
1 — no `bw` or a `read` call failed (other ids still attempted); 2 — empty text / bad
--date / invalid config / archive directory unavailable (no archive); 3 — input stale,
invalid or missing among other inputs with explicit --date, digest mode only
(no archive, nothing marked read).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import news_config as ncfg  # noqa: E402
from finish_life import home_dir, load_cfg, resolve_day, stale_reason, valid_day  # noqa: E402
from finish_mark import mark  # noqa: E402
from reader_bin import resolve_reader_bin  # noqa: E402


def _file_text(raw: str, home: Path) -> str:
    """Read the brief only from a regular UTF-8 file inside the data dir or temp dir."""
    p = Path(raw).expanduser()
    if p.is_symlink():
        raise OSError(f"symlink refused: {raw}")
    rp = p.resolve()
    roots = (Path(tempfile.gettempdir()).resolve(), home.resolve())
    if not any(rp == r or r in rp.parents for r in roots):
        raise OSError(f"path outside data dir/temp dir: {raw}")
    if not rp.is_file():
        raise OSError(f"not a regular file: {raw}")
    return rp.read_bytes().decode("utf-8")


def _write_archive(arch: Path, day: str, text: str) -> Path:
    """Exclusive-create archive; never overwrite, clean up a failed partial write."""
    if arch.is_symlink():
        raise OSError("archive directory is a symlink")
    if arch.exists() and not arch.is_dir():
        raise OSError("archive path is not a directory")
    arch.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%H%M%S")
    names = [f"{day}.md", f"{day}-{stamp}.md"] + [f"{day}-{stamp}-{i}.md" for i in range(1, 1000)]
    for name in names:
        dst = arch / name
        try:
            with open(dst, "x", encoding="utf-8") as f:   # never overwrite an archive
                f.write(text)
            return dst
        except FileExistsError:
            continue
        except (OSError, UnicodeError):
            try:
                dst.unlink()                # no 0-byte partial archive left behind
            except OSError:
                pass
            raise
    raise OSError("no free archive name")


def main(argv=None) -> int:
    ncfg.safe_stdio()
    ap = argparse.ArgumentParser(
        description="Архівувати дайджест у $NEWS_DIGEST_HOME/cache і позначити цитовані статті прочитаними.")
    ap.add_argument("--file", help="шлях до markdown файлу з дайджестом (у temp або каталозі даних)")
    ap.add_argument("--stdin", action="store_true", help="читати дайджест зі stdin")
    ap.add_argument("--no-read-all", action="store_true",
                    help="архівувати, але не позначати жодної статті прочитаною")
    ap.add_argument("--mode", choices=("digest", "topic", "urls"), default="digest",
                    help="режим прогону (дефолт digest); topic/urls: без свіжості й ніколи не позначає")
    ap.add_argument("--home", help="каталог даних (дефолт $NEWS_DIGEST_HOME або ~/.hermes/news-digest)")
    ap.add_argument("--date", help="ім'я архіву (YYYY-MM-DD, дефолт сьогодні)")
    ap.add_argument("--print-config", action="store_true",
                    help="показати home/archive_dir/adapter/config_broken/bw_bin/bw_db/freshness_hours")
    args = ap.parse_args(argv)
    if args.date is not None and not valid_day(args.date):
        print(f"finish: --date має бути YYYY-MM-DD (отримано {args.date!r})", file=sys.stderr)
        return 2

    home = home_dir(args.home)
    arch = home / "cache"
    cfg, errs, explicit = load_cfg(home)
    broken_cfg = bool(errs)
    if broken_cfg:
        for m in errs:
            print(f"finish: конфіг невалідний — {m}", file=sys.stderr)
    src = cfg.get("sources") if isinstance(cfg.get("sources"), dict) else {}
    fh = cfg.get("freshness_hours")
    bw = resolve_reader_bin(str(src.get("bw_bin") or ""))
    db = Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()
    adapter = str(src.get("adapter") or "").strip().lower()

    if args.print_config:
        print(json.dumps({"home": str(home), "archive_dir": str(arch),
                          "adapter": adapter if explicit else "",
                          "config_broken": broken_cfg,
                          "bw_bin": str(bw) if bw else None,
                          "bw_db": str(db),
                          "freshness_hours": fh},
                         ensure_ascii=False, indent=2))
        return 2 if broken_cfg else 0
    if broken_cfg:
        print("finish: config.yaml невалідний — нічого не зроблено (архів не записано)",
              file=sys.stderr)
        return 2

    if args.stdin:
        try:
            text = sys.stdin.buffer.read().decode("utf-8")
        except UnicodeDecodeError as e:
            print(f"finish: --stdin не є UTF-8 ({e}) — нічого не зроблено", file=sys.stderr)
            return 2
    elif args.file:
        try:
            text = _file_text(args.file, home)
        except (OSError, UnicodeDecodeError) as e:
            print(f"finish: не читається {args.file}: {e}", file=sys.stderr)
            return 2
    else:
        print("finish: треба --file PATH або --stdin", file=sys.stderr)
        return 2
    if not text.strip():
        print("finish: дайджест порожній — нічого архівувати", file=sys.stderr)
        return 2

    day = resolve_day(home, args.date, date.today().isoformat(), args.mode, adapter or "blogwatcher")
    if args.mode == "digest":
        stale = stale_reason(home, day, fh, adapter or "blogwatcher",
                             date_explicit=bool(args.date))
        if stale:
            print(f"finish: {stale} — архів не записано, нічого не позначено "
                  f"(SKILL: застарілий вхід не архівується)", file=sys.stderr)
            return 3                   # 3 ≠ 0: cron/watchdog must see the digest was not delivered
    try:
        dst = _write_archive(arch, day, text)
    except (OSError, UnicodeError) as e:
        print(f"finish: архів не записано ({arch}): {e}", file=sys.stderr)
        return 2
    print(f"архів: {dst} ({len(text)} симв.)")

    if args.no_read_all:
        return 0
    if args.mode != "digest":
        print(f"read пропущено: режим {args.mode} — черга читача не змінюється", file=sys.stderr)
        return 0
    return mark(home, day, text, src, explicit, bw, db)


if __name__ == "__main__":
    sys.exit(main())
