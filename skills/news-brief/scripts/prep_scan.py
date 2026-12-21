"""prep_scan.py — feed auto-sync + `bw scan` step for prep.py."""
from __future__ import annotations

import subprocess
import sys


def auto_sync_feeds(home, cfg) -> None:
    """Call feeds.py auto_sync before scan; warn (never fail) on error."""
    try:
        import feeds as feeds_mod  # noqa: PLC0415
        feeds_mod.auto_sync(home, cfg)
    except Exception as e:  # noqa: BLE001
        print(f"prep: warning — синк фідів не вдався ({type(e).__name__}: {e}) "
              f"`python3 scripts/feeds.py sync --apply` вручну", file=sys.stderr)


def reader_gate(adapter: str, explicit: bool, bw, src: dict) -> str:
    """Error line when explicit blogwatcher has no validated reader binary (nothing read)."""
    if adapter == "blogwatcher" and explicit and not bw:
        raw = str((src or {}).get("bw_bin") or "").strip()
        return (f"prep: reader binary {raw or 'blogwatcher-cli'} is not an existing executable "
                f"file — set sources.bw_bin to one or install blogwatcher-cli; nothing read, "
                f"state unchanged")
    return ""


def scan_step(args, adapter: str, adapter_explicit: bool, bw, db, home, cfg) -> str:
    """Returns the `scan: ...` summary line; calls auto_sync before scan."""
    if not args.no_scan and adapter == "blogwatcher" and adapter_explicit:
        auto_sync_feeds(home, cfg)
    if adapter == "blogwatcher" and not args.no_scan and not adapter_explicit:
        return ("scan: пропущено (sources.adapter не задано явно — додай його в "
                "config.yaml, щоб дозволити scan)")
    if adapter == "blogwatcher" and not args.no_scan:
        if bw and bw.exists():
            try:
                r = subprocess.run([str(bw), "--db", str(db), "scan"],
                                   capture_output=True, text=True, timeout=300)
                tail = (r.stdout or "").strip().splitlines()
                note = f"scan: exit {r.returncode}" + (f" · {tail[-1][:90]}" if tail else "")
                if r.returncode != 0:
                    print(f"prep: warning — scan завершився з кодом {r.returncode}: "
                          f"вхід містить старі дані, нові статті не підтягнуто",
                          file=sys.stderr)
                return note
            except Exception as e:  # noqa: BLE001
                return f"scan: помилка {type(e).__name__}"
        return f"scan: пропущено (нема {bw or 'blogwatcher-cli у PATH'})"
    return "scan: пропущено"
