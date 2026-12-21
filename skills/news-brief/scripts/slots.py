#!/usr/bin/env python3
"""slots.py — deterministic half of news-brief: CLI + public facade of the one slot owner.

  python3 scripts/slots.py --input candidates.json [--config config.yaml] [--out result.json]

The arithmetic is implemented in slots_core.py / slots_select.py / slots_quota.py /
slots_result.py and re-exported here (`select`, `weakest_of`, `quota_match`, `_flags`,
`TIER_RANK`, `QUOTA_NAMES`) so tests and callers have ONE import surface.
Schema: assets/slots-input.schema.json / slots-output.schema.json.
Exit: 0 ok; 2 bad input/usage/config.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from slots_core import (QUOTA_NAMES, TIER_RANK, _flags, _fmt, _int_or,  # noqa: E402,F401
                        quota_match, weakest_of)
from slots_select import select  # noqa: E402,F401


def _resolve_config(data):
    """Raw config mapping (--config YAML or embedded in the input JSON) → resolved config."""
    import news_config as ncfg
    cfg = ncfg.resolve_config(data, "slots")
    errs = ncfg.validate(cfg)
    if errs:
        raise ValueError("конфіг невалідний — " + "; ".join(errs))
    return cfg


def _load_config(path):
    """Raw --config YAML: shared news_config path (defaults + merge + normalize + validate)."""
    import news_config as ncfg
    if ncfg.yaml is None:
        raise ValueError(ncfg.yaml_missing_msg())
    try:
        with open(path, encoding="utf-8") as f:
            data = ncfg.yaml.safe_load(f) or {}
    except ncfg.yaml.YAMLError as e:
        raise ValueError(f"config.yaml не парситься ({type(e).__name__}: {e})")
    return _resolve_config(data)


def _default_config():
    """CLI default: $NEWS_DIGEST_HOME/config.yaml if present, else example defaults."""
    import news_config as ncfg
    home = ncfg.home_dir()
    home_cfg = home / "config.yaml"
    if home_cfg.exists():
        cfg = ncfg.load_config(home, prog="slots")
        errs = list(ncfg.LOAD_ERRORS) + ncfg.validate(cfg)
        if errs:
            raise ValueError("конфіг невалідний — " + "; ".join(errs))
        return cfg
    return _resolve_config({})


def main(argv=None):
    import news_config as _ncfg
    _ncfg.safe_stdio()
    ap = argparse.ArgumentParser(description="news-brief selection: ranked candidates → published set")
    ap.add_argument("--input", required=True, help="candidates JSON (see module docstring)")
    ap.add_argument("--config", help="config.yaml (default: input['config'])")
    ap.add_argument("--out", help="write result JSON here instead of stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0)
    try:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
            raise ValueError("input JSON must be an object with a `candidates` list")
        cfg = (_load_config(args.config) if args.config
               else _resolve_config(data["config"]) if data.get("config") is not None
               else _default_config())
        res = select(data["candidates"], cfg, data.get("counts"))
        text = json.dumps(res, ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text + "\n")
        else:
            print(text)
    except (OSError, ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
        print(f"slots: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
