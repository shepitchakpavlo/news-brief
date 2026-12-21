"""finish_life.py — lifecycle helpers for finish.py (config, freshness, date, midnight)."""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import news_config as ncfg

DEFAULT_HOME = ncfg.DEFAULT_HOME


def home_dir(override: str = None) -> Path:
    return ncfg.home_dir(override)


valid_day = ncfg.valid_day


def load_cfg(home: Path):
    """(cfg, errs, explicit) — shared news_config loader + validator (same as prep.py)."""
    if (home / "config.yaml").exists():
        cfg = ncfg.load_config(home, prog="finish")
        errs = list(ncfg.LOAD_ERRORS)
    else:
        cfg = ncfg.defaults_from_example()
        cfg["_adapter_explicit"] = False
        cfg["_raw_sources"] = {}
        cfg["_labels_raw"] = None
        errs = []
    errs += ncfg.validate(cfg)
    return cfg, errs, bool(cfg.get("_adapter_explicit"))


def stale_reason(home: Path, day: str, hours, adapter: str = "blogwatcher",
                 date_explicit: bool = True) -> str:
    """Empty if the input is fresh; otherwise why archive and marking are forbidden.

    Missing/broken input is NOT fresh: no input_*.json at all (topic/urls), adapter none
    (freshness does not apply), or default date without input (not explicit --date) are
    input-less modes. A stale/invalid/differently-dated input in digest mode blocks.
    """
    if adapter == "none":
        return ""                          # no reader — input freshness is irrelevant
    inp = home / "cache" / f"input_{day}.json"
    if not inp.exists():
        others = sorted(p.name for p in (home / "cache").glob("input_*.json"))
        if not others or not date_explicit:
            return ""                      # no input at all (topic/urls) / default date
        return (f"немає входу {inp.name} (у cache є {', '.join(others[:3])}) — "
                f"перезапусти prep.py на дату прогону")
    try:
        data = json.loads(inp.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return f"вхід {inp.name} не парситься ({type(e).__name__}) — перезапусти prep.py"
    if not isinstance(data, dict):
        return f"вхід {inp.name} — не мапа ({type(data).__name__})"
    raw_gen = data.get("generated_at")
    if not isinstance(raw_gen, str) or not raw_gen.strip():
        return f"у вході {inp.name} немає generated_at — свіжість не підтверджена"
    try:
        gen = datetime.fromisoformat(raw_gen.strip().replace("Z", "+00:00"))
    except ValueError:
        return f"у вході {inp.name} невалідний generated_at ({raw_gen!r})"
    if gen.tzinfo is None:
        gen = gen.replace(tzinfo=timezone.utc)
    try:
        limit = float(hours)
    except (TypeError, ValueError):
        return f"freshness_hours невалідний ({hours!r})"
    if not math.isfinite(limit) or limit <= 0:
        return f"freshness_hours невалідний ({hours!r})"
    age_h = (datetime.now(timezone.utc) - gen).total_seconds() / 3600
    if age_h <= limit:
        return ""
    return (f"вхід застарілий: {age_h:.1f} год > freshness_hours={hours} "
            f"(generated_at {gen.isoformat()})")


def latest_input_day(home: Path, today: str = "") -> str:
    """Newest date among `cache/input_*.json` (dates > today ignored); "" if none."""
    days = []
    for p in (home / "cache").glob("input_*.json"):
        d = p.stem[len("input_"):]
        if len(d) != 10:
            continue
        try:
            date.fromisoformat(d)
        except ValueError:
            continue
        if today and d > today:
            continue                    # a future input cannot be the archive date
        days.append(d)
    return max(days) if days else ""


def resolve_day(home: Path, day_arg, today: str, mode: str,
                adapter: str = "blogwatcher") -> str:
    """Archive date: explicit --date; otherwise today.

    In digest with default date and no `input_<today>.json`, adopt yesterday's input ONLY
    for a real midnight crossing: newest non-future input is today-1, no archive for it
    exists (input unconsumed), adapter is not none. Never for older/future/consumed inputs;
    adapter none always uses today.
    """
    day = day_arg or today
    if mode != "digest" or day_arg or adapter == "none":
        return day
    if (home / "cache" / f"input_{day}.json").exists():
        return day
    try:
        yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    except ValueError:
        return day
    latest = latest_input_day(home, today)
    if latest != yesterday:
        return day
    cache = home / "cache"
    if (cache / f"{latest}.md").exists() or any(cache.glob(f"{latest}-*.md")):
        return day                      # archive exists — input consumed; do not shift
    return latest
