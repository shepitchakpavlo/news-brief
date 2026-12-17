#!/usr/bin/env python3
"""prep.py — deterministic pre-step of the news digest (ported version).

Does the mechanical part of the pipeline:
  1) `bw scan` (pull new articles into SQLite) — if the adapter is blogwatcher,
  2) reads UNREAD articles straight from the blogwatcher DB (title, blog, url, date, categories),
  3) adds the interests.md and feedback.md files from the data directory,
  4) writes $NEWS_DIGEST_HOME/cache/input_<date>.json and prints a 3-line summary.

The agent then only reads the JSON and does the selection, URL verification and digest text.

Data directory: $NEWS_DIGEST_HOME (default ~/.hermes/news-digest).
Config: $NEWS_DIGEST_HOME/config.yaml. A missing file = defaults from assets/config.example.yaml;
an existing but invalid one (syntax, type, range) = exit 2 without reading the DB.

Exit: 0 — ok; 1 — failed to read the DB/input; 2 — usage/config error.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

try:  # PyYAML is optional: without it the built-in defaults below apply
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_HOME = "~/.hermes/news-digest"
LEGACY_DIR = "~/.hermes"  # where interests.md/feedback.md lived before v3
LEGACY_FILES = {"interests": "news-interests.md", "feedback": "news-feedback.md"}
# adapter is an enum, not a free string. Direct RSS/Atom feeds do not live here:
# the rss-feeds skill reads them in topic/urls modes, because the schema has no key for them.
ADAPTERS = ("blogwatcher", "none")
ARBITERS = ("fx_over_security",)
DELIVERY_TARGETS = ("local", "origin", "bot-chat")
EXAMPLE = Path(__file__).resolve().parent.parent / "assets" / "config.example.yaml"

# Fallback copy of assets/config.example.yaml for the case without PyYAML.
# The authoritative file is assets/config.example.yaml (read at startup if yaml is available).
DEFAULTS = {
    "version": 1,
    "language": "en",
    "cap": 15,
    "freshness_hours": 12,
    "security_ceiling": 3,
    "sections": ["Laws & Government", "Politics", "Technology & AI",
                 "Tech & Jobs", "World"],
    "sources": {
        "adapter": "blogwatcher",
        "bw_bin": "",  # empty = look for `blogwatcher-cli` on PATH
        "bw_db": "~/.blogwatcher-cli/blogwatcher-cli.db",
    },
    "quotas": {
        "fx": {"pattern": ["rate", "euro", "dollar", "tariff", "tax", "salary", "uah"],
               "min_slots": 1, "max_slots": 2},
        "security": {"pattern": ["shelling", "strike", "security", "war", "energ"],
                     "min_slots": 1, "max_slots": 3},
        "arbiter": "fx_over_security",
    },
    "delivery": {"target": "local"},
    "feeds": {"auto_sync": True, "feeds": []},
}
KNOWN_TOP = set(DEFAULTS) | {"labels"}   # labels is read by the agent, but the key is legal — not a warning
LOAD_ERRORS: list = []                   # file-level errors (does not parse / not a mapping)


def home_dir(override: str = None) -> Path:
    raw = override or os.environ.get("NEWS_DIGEST_HOME") or DEFAULT_HOME
    return Path(raw).expanduser()


def defaults_from_example() -> dict:
    """Defaults = assets/config.example.yaml (single source of truth), with a built-in fallback."""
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


def deep_merge(dst: dict, src: dict, path: str) -> None:
    """Recursive merge with a warning on unknown nested keys.

    A one-level `update` wiped whole sub-maps: `quotas: {fx: {min_slots: 2}}`
    erased `pattern` and `max_slots`, while the print of `quotas.fx.max_slot` passed silently.
    """
    for k, v in src.items():
        full = f"{path}.{k}"
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v, full)
        else:
            if k not in dst:
                print(f"prep: warning — unknown config key `{full}` (ignored)",
                      file=sys.stderr)
                continue
            dst[k] = v


def load_config(home: Path) -> dict:
    cfg = defaults_from_example()
    path = home / "config.yaml"
    if not path.exists():
        if yaml is not None:
            print(f"prep: config {path} is missing — defaults (see references/setup.md, init mode)",
                  file=sys.stderr)
        return cfg
    if yaml is None:
        print("prep: PyYAML is not installed — config ignored, defaults "
              "(`python3 -m pip install pyyaml`)", file=sys.stderr)
        return cfg
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as e:  # noqa: BLE001
        # The file EXISTS but does not parse — this is not "no config": silent defaults here would
        # mean that a typo in YAML swaps cap/sections/adapter for the author's example.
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
            deep_merge(cfg[k], v, k)   # deep: `quotas: {fx: {min_slots: 2}}` must not wipe pattern
        else:
            cfg[k] = v
    if isinstance(cfg.get("sources"), dict):
        cfg["sources"]["adapter"] = str(cfg["sources"].get("adapter") or "").strip().lower()
    # Mutation (scan writes to the DB) requires explicit consent: if `sources.adapter` is not set
    # in the file, the default stays readable and scan does not run. Otherwise a minimal `version: 1`
    # silently scans someone else's reader — that is exactly what happened in review.
    src_raw = data.get("sources")
    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw
    cfg["_raw_sources"] = src_raw if isinstance(src_raw, dict) else {}
    return cfg


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate(cfg: dict) -> list:
    """Types and ranges of keys. Returns a list of errors (empty = config ok).

    `cap` is an integer ≥ 1: zero/fractional/string produce an empty digest, which is then
    archived and swallows the whole queue through read-all.
    """
    e = []
    cap = cfg.get("cap")
    if not _is_int(cap) or cap < 1:
        e.append(f"`cap`: an integer ≥ 1 (got {cap!r})")
    ceil = cfg.get("security_ceiling")
    if not _is_int(ceil) or ceil < 0:
        e.append(f"`security_ceiling`: an integer ≥ 0 (got {ceil!r})")
    elif _is_int(cap) and cap >= 1 and ceil > cap:
        e.append(f"`security_ceiling`: ≤ cap={cap}, because the ceiling cannot exceed the budget "
                 f"(got {ceil})")
    fh = cfg.get("freshness_hours")
    if isinstance(fh, bool) or not isinstance(fh, (int, float)) or fh <= 0:
        e.append(f"`freshness_hours`: a number > 0 (got {fh!r})")
    lang = cfg.get("language")
    if not isinstance(lang, str) or not lang.strip():
        e.append(f"`language`: a non-empty string (got {lang!r})")
    secs = cfg.get("sections")
    if (not isinstance(secs, list) or not secs
            or not all(isinstance(s, str) and s.strip() for s in secs)):
        e.append(f"`sections`: a non-empty list of strings (got {secs!r})")
    src = cfg.get("sources")
    if not isinstance(src, dict):
        e.append(f"`sources`: a mapping (got {src!r})")
    elif src.get("adapter") not in ADAPTERS:
        why = (" — direct feeds by URL are read by the `rss-feeds` skill in topic/urls modes; "
               "the schema has no key for them") if src.get("adapter") == "rss" else ""
        e.append(f"`sources.adapter`: blogwatcher or none (got {src.get('adapter')!r}){why}")
    quotas = cfg.get("quotas")
    if not isinstance(quotas, dict):
        e.append(f"`quotas`: a mapping (got {quotas!r})")
    else:
        arb = quotas.get("arbiter")
        if arb not in ARBITERS:
            e.append(f"`quotas.arbiter`: one of {sorted(ARBITERS)} (got {arb!r}) — "
                     f"the skill implements no other value, so accepting it means silently "
                     f"running against the config")
        sec_q = quotas.get("security")
        if isinstance(sec_q, dict):
            smax = sec_q.get("max_slots")
            if _is_int(smax) and _is_int(ceil) and smax != ceil:
                e.append(f"`quotas.security.max_slots`: must equal "
                         f"`security_ceiling`={ceil} (got {smax}) — it is the same "
                         f"limit; two different numbers make the behaviour undefined")
    labels = cfg.get("labels")
    if labels is not None and not isinstance(labels, dict):
        e.append(f"`labels`: a mapping (got {labels!r})")
    dl = cfg.get("delivery")
    if not isinstance(dl, dict):
        e.append(f"`delivery`: a mapping (got {dl!r})")
    else:
        tgt = str(dl.get("target") or "")
        tg_ok = tgt.startswith("telegram:") and tgt[len("telegram:"):].strip().isdigit()
        if not (tgt in DELIVERY_TARGETS or tg_ok):
            e.append(f"`delivery.target`: {' | '.join(DELIVERY_TARGETS)} or telegram:<numeric id> "
                     f"(got {tgt!r}) — an unknown value may send the digest "
                     f"to someone else's chat")
    epilogue = validate_quotas(quotas)
    e.extend(epilogue)
    return e


def validate_quotas(quotas) -> list:
    """Quotas are the main protection for money and security topics; a broken node removes it silently."""
    e = []
    if not isinstance(quotas, dict):
        return e                      # the type was already checked above
    for name in ("fx", "security", "niche"):
        if name not in quotas:
            continue
        q = quotas[name]
        if not isinstance(q, dict):
            e.append(f"`quotas.{name}`: a mapping with pattern/min_slots/max_slots "
                     f"(got {type(q).__name__}) — otherwise the quota vanishes without a trace")
            continue
        pat = q.get("pattern")
        if pat is not None and (not isinstance(pat, list) or not pat
                                or not all(isinstance(s, str) and s.strip() for s in pat)):
            e.append(f"`quotas.{name}.pattern`: a non-empty list of strings (got {pat!r})")
        mn, mx = q.get("min_slots"), q.get("max_slots")
        if mn is not None and (not _is_int(mn) or mn < 0):
            e.append(f"`quotas.{name}.min_slots`: an integer ≥ 0 (got {mn!r})")
        if mx is not None and (not _is_int(mx) or mx < 1):
            e.append(f"`quotas.{name}.max_slots`: an integer ≥ 1 (got {mx!r})")
        if _is_int(mn) and _is_int(mx) and mn > mx:
            e.append(f"`quotas.{name}`: min_slots={mn} > max_slots={mx} — the guarantee exceeds "
                     f"the ceiling, slot arithmetic is undefined")
    return e


def legacy_note() -> str:
    """A hint line if a pre-v3 profile sits in the default Hermes directory."""
    hits = [f"{LEGACY_DIR}/{n}" for n in LEGACY_FILES.values()
            if Path(LEGACY_DIR, n).expanduser().exists()]
    if not hits:
        return ""
    return (f"prep: found an old profile {', '.join(hits)} — IF THIS IS YOUR previous profile, "
            f"import it (cp) instead of the template from assets/; if you are new here — the profile is not yours, "
            f"take the template (references/setup.md §4, §8)")


def _executable(p) -> bool:
    """True only for an existing regular executable file."""
    try:
        return p is not None and p.is_file() and os.access(p, os.X_OK)
    except OSError:
        return False


def resolve_bw(raw: str):
    """sources.bw_bin — an explicit override path; empty → `blogwatcher-cli` on PATH.

    A bare name is resolved with shutil.which; the result must be an existing regular
    executable file, otherwise None (callers refuse instead of running it).
    """
    raw = (raw or "").strip()
    if raw:
        cand = Path(raw).expanduser()
        if os.sep not in raw and (os.altsep is None or os.altsep not in raw):
            found = shutil.which(raw)
            cand = Path(found) if found else None
    else:
        found = shutil.which("blogwatcher-cli")
        cand = Path(found) if found else None
    return cand if _executable(cand) else None


def read_text(p: Path, legacy: str = "") -> str:
    """A file from the data directory; if missing — the legacy path (migration from the old directory)."""
    for cand in (p, Path(legacy).expanduser() if legacy else None):
        if cand and cand.exists():
            try:
                return cand.read_text(encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Assemble the digest input: bw scan + unread articles → cache/input_<date>.json")
    ap.add_argument("--home", help="data directory (default $NEWS_DIGEST_HOME or ~/.hermes/news-digest)")
    ap.add_argument("--date", help="date in the file name (YYYY-MM-DD, default today)")
    ap.add_argument("--no-scan", action="store_true", help="do not run `bw scan`")
    ap.add_argument("--print-config", action="store_true", help="print the resolved config and exit")
    ap.add_argument("--force-defaults", action="store_true",
                    help="work without config.yaml on defaults (tests only)")
    args = ap.parse_args()

    home = home_dir(args.home)
    if not (home / "config.yaml").exists() and not args.force_defaults:
        print(f"prep: config {home / 'config.yaml'} is missing — init needed: create config.yaml "
              f"from assets/config.example.yaml (references/setup.md §4).\n"
              f"prep: nothing read, state unchanged. For tests — --force-defaults",
              file=sys.stderr)
        note = legacy_note()
        if note:
            print(note, file=sys.stderr)
        return 2
    cfg = load_config(home)
    if LOAD_ERRORS:
        for m in LOAD_ERRORS:
            print(f"prep: invalid config — {m}", file=sys.stderr)
        print("prep: nothing read, state unchanged", file=sys.stderr)
        return 2
    errs = validate(cfg)
    if errs:
        for m in errs:
            print(f"prep: invalid config — {m}", file=sys.stderr)
        print("prep: fix config.yaml (references/setup.md §5); nothing read, "
              "state unchanged", file=sys.stderr)
        return 2
    src = cfg["sources"]
    lang = str(cfg.get("language") or "")
    if lang and not lang.lower().startswith("uk"):
        cyr = [f"quotas.{n}.pattern" for n, q in (cfg.get("quotas") or {}).items()
               if isinstance(q, dict) and any(
                   any("\u0430" <= ch.lower() <= "\u044f" or ch.lower() in "\u0456\u0457\u0454\u0491" for ch in str(p))
                   for p in (q.get("pattern") or []))]
        if cyr:
            print(f"prep: warning — language={lang}, but {', '.join(cyr)} contain "
                  f"Cyrillic: the quotas will not match English-language headlines and will run "
                  f"silently idle. Translate the pattern to the language of your feeds",
                  file=sys.stderr)
    db = Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()
    adapter = str(src.get("adapter") or "blogwatcher").lower()
    out_dir = home / "cache"
    # resolve the reader only when it really is the source: with adapter none the path is not needed
    # and must not leak into the payload/output
    bw = resolve_bw(str(src.get("bw_bin") or "")) if adapter == "blogwatcher" else None
    if adapter == "blogwatcher" and bw is None:
        raw_bw = str(src.get("bw_bin") or "").strip()
        print(f"prep: reader binary {raw_bw or 'blogwatcher-cli'} is not an existing executable "
              f"file — set sources.bw_bin to one or install blogwatcher-cli; "
              f"nothing read, state unchanged", file=sys.stderr)
        return 2
    cfg["sources"]["bw_bin"] = str(bw) if bw else ""
    # legacy files are read only for the default directory: another NEWS_DIGEST_HOME is isolated
    legacy = home.expanduser().resolve() == Path(DEFAULT_HOME).expanduser().resolve()
    if legacy:
        for key, name in LEGACY_FILES.items():
            own, old = home / f"{key}.md", Path(LEGACY_DIR, name).expanduser()
            if own.exists() and old.exists():
                print(f"prep: warning — {own} shadows legacy {old}; if it is a template "
                      f"and not your profile, rewrite it from the legacy file (references/setup.md §8)",
                      file=sys.stderr)

    if args.print_config:
        explicit = bool(cfg.get("_adapter_explicit"))   # before cleaning the service keys
        raw_src = cfg.get("_raw_sources") or {}
        for k in [k for k in cfg if k.startswith("_")]:
            cfg.pop(k)                      # service keys are not part of the schema
        src = cfg.get("sources") or {}
        adapter = str(src.get("adapter") or "blogwatcher").lower()
        cfg["_resolved"] = {
            "db": str(Path(str(src.get("bw_db") or "~/.blogwatcher-cli/blogwatcher-cli.db")).expanduser()),
            "db_is_default": not raw_src.get("bw_db"),
            "adapter_explicit": explicit,
        }
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        if adapter == "blogwatcher" and not cfg["_resolved"]["adapter_explicit"]:
            print(f"prep: warning — `sources` is not set: the default DB will be read "
                  f"{cfg['_resolved']['db']}. If that is not your reader — `sources.adapter: none`",
                  file=sys.stderr)
        return 0

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"prep: directory {out_dir} is unavailable: {e}", file=sys.stderr)
        return 2

    scan_note = "scan: skipped"
    adapter_explicit = bool(cfg.pop("_adapter_explicit", False))
    # Feeds are derived from topics: if interests.md or the feeds block changed — add
    # the missing feeds to the reader BEFORE scan, so new feeds land in this same run.
    if not args.no_scan:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import feeds as feeds_mod  # noqa: PLC0415
            feeds_mod.auto_sync(home, cfg)
        except Exception as e:  # noqa: BLE001
            print(f"prep: warning — feed sync failed ({type(e).__name__}: {e}) "
                  f"`python3 scripts/feeds.py sync --apply` manually", file=sys.stderr)
    if adapter == "blogwatcher" and not args.no_scan and not adapter_explicit:
        scan_note = ("scan: skipped (sources.adapter is not set explicitly — add it to "
                     "config.yaml to allow scan)")
    elif adapter == "blogwatcher" and not args.no_scan:
        if bw:                       # already validated as an existing executable file
            try:
                r = subprocess.run([str(bw), "--db", str(db), "scan"],
                                   capture_output=True, text=True, timeout=300)
                tail = (r.stdout or "").strip().splitlines()
                scan_note = f"scan: exit {r.returncode}" + (f" · {tail[-1][:90]}" if tail else "")
                if r.returncode != 0:
                    print(f"prep: warning — scan exited with code {r.returncode}: "
                          f"the input holds stale data, new articles were not pulled",
                          file=sys.stderr)
            except Exception as e:  # noqa: BLE001
                scan_note = f"scan: error {type(e).__name__}"
        else:
            scan_note = f"scan: skipped (no {bw or 'blogwatcher-cli on PATH'})"

    articles = []
    if adapter == "blogwatcher" and not adapter_explicit:
        print(f"prep: warning — `sources` is not set, so the default DB {db} is read. "
              f"If that is not your reader — write `sources.adapter: none` (references/setup.md §5)",
              file=sys.stderr)
    if adapter == "blogwatcher":
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            con.row_factory = sqlite3.Row
            rows = con.execute(
                "SELECT a.title, a.url, a.published_date, a.categories, b.name AS blog "
                "FROM articles a JOIN blogs b ON b.id = a.blog_id "
                "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date DESC").fetchall()
            for r in rows:
                articles.append({"blog": r["blog"], "category": "", "title": r["title"],
                                 "url": r["url"], "published": str(r["published_date"] or "")[:10],
                                 "tags": (r["categories"] + " ") if r["categories"] else ""})
        except Exception as e:  # noqa: BLE001
            print(f"prep: ERROR reading the blogwatcher DB ({db}): {e}", file=sys.stderr)
            return 1
    else:
        print(f"prep: adapter `{adapter}` — articles are not read from the DB "
              f"(the input is assembled by hand: RSS/links)", file=sys.stderr)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "unread_count": len(articles),
        "articles": articles,
        "interests": read_text(home / "interests.md",
                               f"{LEGACY_DIR}/news-interests.md" if legacy else ""),
        "feedback": read_text(home / "feedback.md",
                              f"{LEGACY_DIR}/news-feedback.md" if legacy else ""),
        "config": cfg,
    }
    day = args.date or date.today().isoformat()
    out = out_dir / f"input_{day}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    by_blog = {}
    for a in articles:
        by_blog[a["blog"]] = by_blog.get(a["blog"], 0) + 1
    print(f"news-prep: {scan_note}")
    print(f"news-prep: unread {len(articles)} from {len(by_blog)} feeds")
    print(f"news-prep: → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
