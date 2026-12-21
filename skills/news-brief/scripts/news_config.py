#!/usr/bin/env python3
"""news_config.py — single owner of config defaults, loading, validation, paths, DB URI.

Every script (prep, slots, finish, feeds, digest) imports this module: no script re-parses
`config.yaml` or re-declares a default. Defaults are `assets/config.example.yaml`
(`DEFAULTS` is the embedded copy; the contract test asserts `DEFAULTS ==
defaults_from_example()` when PyYAML is available). Validation lives in news_validate.py.
Config errors are always exit 2 without traceback and without writes. PyYAML (`yaml`) is
required to read `config.yaml`: a missing module is a config error naming the module and
`sys.executable`, never a silent fallback to defaults.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from reader_env import env_home

try:  # PyYAML — required for config.yaml (без нього load_config → LOAD_ERRORS → exit 2)
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

from news_defaults import (  # noqa: E402,F401
    ADAPTERS, ARBITERS, DEFAULT_HOME, DELIVERY_TARGETS, DEFAULTS, KNOWN_TOP,
    LABEL_KEYS, LEGACY_DIR, LEGACY_FILES, QUOTA_NAMES,
)
from news_util import safe_stdio, sqlite_ro, yaml_missing_msg  # noqa: E402,F401
from news_validate import (_is_int, _labels_missing, _placeholder_fields,  # noqa: E402,F401
                           validate, validate_quotas)
import re  # noqa: E402

EXAMPLE = Path(__file__).resolve().parent.parent / "assets" / "config.example.yaml"
LOAD_ERRORS: list = []      # file-level errors (does not parse / not a mapping)


def home_dir(override: str = None) -> Path:
    raw = override or env_home() or DEFAULT_HOME
    return Path(raw).expanduser()


def valid_day(s: str) -> bool:
    """`--date`: exactly `YYYY-MM-DD` (path, suffix or impossible date → exit 2)."""
    return (isinstance(s, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s) is not None
            and _date_ok(s))


def _date_ok(s: str) -> bool:
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def defaults_from_example() -> dict:
    """Defaults = assets/config.example.yaml (single source of truth), with embedded fallback."""
    cfg = json.loads(json.dumps(DEFAULTS))  # deep copy without import copy
    if yaml is None or not EXAMPLE.exists():
        return cfg
    try:
        data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return cfg
    if not isinstance(data, dict):
        return cfg
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def _quota_seed(name: str) -> dict:
    seed = {"pattern": None, "min_slots": None, "max_slots": None}
    if name == "niche":
        seed.update({"min_slots": 0, "max_slots": 1, "seen_key": "seen_issue_ids"})
    return seed


def deep_merge(dst: dict, src: dict, path: str, prog: str = "prep") -> None:
    """Recursive merge + warning on unknown nested keys (a flat update wiped sub-maps)."""
    for k, v in src.items():
        full = f"{path}.{k}"
        if path == "quotas" and k in QUOTA_NAMES:
            if not isinstance(v, dict):
                dst[k] = v             # not a mapping: let validate_quotas exit 2
            elif not isinstance(dst.get(k), dict):
                dst[k] = _quota_seed(k)   # optional niche without a DEFAULTS entry
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v, full, prog)
        else:
            if k not in dst:
                print(f"{prog}: warning — невідомий ключ конфігу `{full}` (проігноровано)",
                      file=sys.stderr)
                continue
            dst[k] = v


def _finish_flags(cfg: dict, data: dict) -> dict:
    """Adapter normalization + service flags for file and inline/--config alike."""
    if isinstance(cfg.get("sources"), dict):
        cfg["sources"]["adapter"] = str(cfg["sources"].get("adapter") or "").strip().lower()
    # Mutation (scan writes to the DB) needs explicit consent: `sources.adapter` in the file.
    src_raw = data.get("sources")
    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw
    cfg["_raw_sources"] = src_raw if isinstance(src_raw, dict) else {}
    raw_labels = data.get("labels")
    cfg["_labels_raw"] = raw_labels if isinstance(raw_labels, dict) else None
    cfg["_labels_present"] = "labels" in data
    raw_feeds = data.get("feeds")
    cfg["_feeds_raw"] = raw_feeds if isinstance(raw_feeds, dict) else None
    return cfg


def _warn_unknown(prog: str, key: str) -> None:
    print(f"{prog}: warning — невідомий ключ конфігу `{key}` (проігноровано)",
          file=sys.stderr)


def resolve_config(data, prog: str = "slots") -> dict:
    """Raw config mapping (--config / inline `config`) → resolved config + flags."""
    if not isinstance(data, dict):
        raise ValueError(f"config.yaml — не мапа (отримано {type(data).__name__})")
    cfg = defaults_from_example()
    for k, v in data.items():
        if k not in KNOWN_TOP:
            _warn_unknown(prog, k)
            continue
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            deep_merge(cfg[k], v, k, prog)
        else:
            cfg[k] = v
    return _finish_flags(cfg, data)


def load_config(home: Path, prog: str = "prep") -> dict:
    cfg = defaults_from_example()
    LOAD_ERRORS.clear()
    path = home / "config.yaml"
    if not path.exists():
        if yaml is not None:
            print(f"{prog}: конфіг {path} відсутній — дефолти (див. references/setup.md, режим init)",
                  file=sys.stderr)
        return cfg
    if yaml is None:
        LOAD_ERRORS.append(yaml_missing_msg())
        return cfg
    try:
        text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
    except Exception as e:  # noqa: BLE001
        # The file EXISTS but does not parse — silent defaults would swap cap/sections/adapter.
        LOAD_ERRORS.append(f"config.yaml не парситься ({type(e).__name__}: {e}) — "
                           f"виправ синтаксис; дефолти НЕ застосовано")
        return cfg
    if data is None and all(not ln.strip() or ln.lstrip().startswith("#")
                            for ln in text.splitlines()):
        data = {}                       # empty/comment-only file → defaults
    if not isinstance(data, dict):
        LOAD_ERRORS.append(f"config.yaml — не мапа (отримано {type(data).__name__})")
        return cfg
    for k, v in data.items():
        if k not in KNOWN_TOP:
            _warn_unknown(prog, k)
            continue
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            deep_merge(cfg[k], v, k, prog)   # deep: `quotas: {fx: {min_slots: 2}}` keeps pattern
        else:
            cfg[k] = v
    return _finish_flags(cfg, data)
