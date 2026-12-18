"""prep_config.py — config load/merge/validate for prep.py.

Defaults = assets/config.example.yaml (single source of truth); missing key → default,
unknown key → warning, wrong type/range → validate() returns errors.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

try:  # PyYAML is required whenever config.yaml exists (fail closed in load_config)
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_HOME = "~/.hermes/news-digest"
ADAPTERS = ("blogwatcher", "none")
ARBITERS = ("fx_over_security",)
DELIVERY_TARGETS = ("local", "origin", "bot-chat")
EXAMPLE = Path(__file__).resolve().parent.parent / "assets" / "config.example.yaml"

# Fallback copy of assets/config.example.yaml, used only with --force-defaults and no PyYAML.
DEFAULTS = {
    "version": 1, "language": "en", "cap": 15, "freshness_hours": 12, "security_ceiling": 3,
    "sections": ["Laws & Government", "Politics", "Technology & AI", "Tech & Jobs", "World"],
    "sources": {"adapter": "blogwatcher", "bw_bin": "",  # empty = `blogwatcher-cli` on PATH
                "bw_db": "~/.blogwatcher-cli/blogwatcher-cli.db"},
    "quotas": {
        "fx": {"pattern": ["rate", "euro", "dollar", "tariff", "tax", "salary", "uah"],
               "min_slots": 1, "max_slots": 2},
        "security": {"pattern": ["shelling", "strike", "security", "war", "energ"],
                     "min_slots": 1, "max_slots": 3},
        "arbiter": "fx_over_security"},
    "delivery": {"target": "local"},
    "feeds": {"auto_sync": True, "feeds": []},
}
KNOWN_TOP = set(DEFAULTS) | {"labels"}   # labels is read by the agent, but the key is legal
LOAD_ERRORS: list = []                   # file-level errors (does not parse / not a mapping)


def home_dir(override: str = None) -> Path:
    raw = override or os.environ.get("NEWS_DIGEST_HOME") or DEFAULT_HOME
    return Path(raw).expanduser()


def defaults_from_example() -> dict:
    """assets/config.example.yaml, with a built-in fallback (deep copy without import copy)."""
    cfg = json.loads(json.dumps(DEFAULTS))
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


def deep_merge(dst: dict, src: dict, path: str) -> None:
    """Recursive merge + warning on unknown nested keys (a flat update wiped sub-maps)."""
    for k, v in src.items():
        full = f"{path}.{k}"
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v, full)
        else:
            if k not in dst:
                print(f"prep: warning — unknown config key `{full}` (ignored)", file=sys.stderr)
                continue
            dst[k] = v


def load_config(home: Path) -> dict | None:
    cfg = defaults_from_example()
    path = home / "config.yaml"
    if not path.exists():
        if yaml is not None:
            print(f"prep: config {path} is missing — defaults (see references/setup.md, init mode)",
                  file=sys.stderr)
        return cfg
    if yaml is None:
        print("prep: PyYAML required to read config.yaml (python3 -m pip install pyyaml) — "
              "nothing read, state unchanged", file=sys.stderr)
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as e:  # noqa: BLE001
        # File EXISTS but does not parse — silent defaults would swap cap/sections/adapter.
        LOAD_ERRORS.append(f"config.yaml does not parse ({type(e).__name__}: {e}) — "
                           f"fix the syntax; defaults NOT applied")
        return cfg
    if not isinstance(data, dict):
        LOAD_ERRORS.append(f"config.yaml is not a mapping (got {type(data).__name__})")
        return cfg
    for k, v in data.items():
        if k not in KNOWN_TOP:
            print(f"prep: warning — unknown config key `{k}` (ignored)", file=sys.stderr)
            continue
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            deep_merge(cfg[k], v, k)   # deep: `quotas: {fx: {min_slots: 2}}` keeps pattern
        else:
            cfg[k] = v
    if isinstance(cfg.get("sources"), dict):
        cfg["sources"]["adapter"] = str(cfg["sources"].get("adapter") or "").strip().lower()
    # Mutation (scan) needs explicit consent: `sources.adapter` must be set in the file.
    src_raw = data.get("sources")
    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw
    cfg["_raw_sources"] = src_raw if isinstance(src_raw, dict) else {}
    return cfg
