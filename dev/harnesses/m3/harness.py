#!/usr/bin/env python3
"""Round-M3 mutation campaign: previously uncovered files (prep/feeds/reader/config-flag/finish_life/schema)."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "skills", "news-brief")
CONTRACT = os.path.join(REPO, "dev", "contract")
ROOT = os.path.join(REPO, "dev", "_work", "m3")
SCRATCH = tempfile.gettempdir()
ENV = dict(os.environ)


def _overlay(wd):
    """Add repo dev/contract test modules to a copied skill workdir."""
    for _f in os.listdir(CONTRACT):
        if _f.endswith(".py"):
            shutil.copy2(os.path.join(CONTRACT, _f), os.path.join(wd, "scripts", _f))
os.makedirs(ROOT, exist_ok=True)

M = [
    ("P01_prep_date_check_removed", "scripts/prep.py",
     "    if args.date is not None and not valid_day(args.date):",
     "    if False:"),
    ("P02_prep_missing_cfg_rc0", "scripts/prep.py",
     "        note = legacy_note(home)\n        if note:\n            print(note, file=sys.stderr)\n        return 2",
     "        note = legacy_note(home)\n        if note:\n            print(note, file=sys.stderr)\n        return 0"),
    ("P03_prep_load_errors_ignored", "scripts/prep.py",
     "    if LOAD_ERRORS:\n        for m in LOAD_ERRORS:",
     "    if False:\n        for m in LOAD_ERRORS:"),
    ("P04_prep_validate_errors_ignored", "scripts/prep.py",
     "    errs = validate(cfg)\n    if errs:",
     "    errs = validate(cfg)\n    if False:"),
    ("P05_prep_service_keys_kept", "scripts/prep.py",
     '    for k in [k for k in cfg if k.startswith("_")]:\n        cfg.pop(k)                      # service keys never reach the payload',
     '    pass                            # service keys kept in the payload'),
    ("P06_prep_implicit_adapter_no_db_read", "scripts/prep.py",
     '    if adapter == "blogwatcher":\n        try:\n            articles = fetch_unread(db)',
     '    if adapter == "blogwatcher" and adapter_explicit:\n        try:\n            articles = fetch_unread(db)'),
    ("P07_prep_none_adapter_reads_db", "scripts/prep.py",
     '    if adapter == "blogwatcher":\n        try:\n            articles = fetch_unread(db)',
     '    if True:\n        try:\n            articles = fetch_unread(db)'),
    ("P08_prep_force_defaults_ignored", "scripts/prep.py",
     '    if not (home / "config.yaml").exists() and not args.force_defaults:',
     '    if not (home / "config.yaml").exists():'),
    ("S01_prep_autosync_skipped", "scripts/prep_scan.py",
     "        feeds_mod.auto_sync(home, cfg)",
     "        pass"),
    ("S02_scan_gate_nonexplicit_runs_scan", "scripts/prep_scan.py",
     '    if adapter == "blogwatcher" and not args.no_scan and not adapter_explicit:\n        return ("scan: пропущено (sources.adapter не задано явно — додай його в "\n                "config.yaml, щоб дозволити scan)")',
     '    if False:\n        return "scan: пропущено"'),
    ("S03_scan_autosync_ignores_no_scan", "scripts/prep_scan.py",
     '    if not args.no_scan and adapter == "blogwatcher" and adapter_explicit:',
     '    if adapter == "blogwatcher" and adapter_explicit:'),
    ("S04_scan_failure_warning_dropped", "scripts/prep_scan.py",
     "                if r.returncode != 0:\n                    print(",
     "                if False:\n                    print("),
    ("S05_reader_gate_non_explicit_blocks", "scripts/prep_scan.py",
     '    if adapter == "blogwatcher" and explicit and not bw:',
     '    if adapter == "blogwatcher" and not bw:'),
    ("W01_legacy_note_ignores_home_isolation", "scripts/prep_warn.py",
     '    if home.expanduser().resolve() != Path(DEFAULT_HOME).expanduser().resolve():\n        return ""',
     '    if False:\n        return ""'),
    ("W02_read_profile_legacy_fallback_dropped", "scripts/prep_warn.py",
     "    for cand in (p, Path(legacy).expanduser() if legacy else None):",
     "    for cand in (p,):"),
    ("W03_language_warnings_always_off", "scripts/prep_warn.py",
     '    if not lang or lang.lower().startswith("uk"):\n        return',
     "    return"),
    ("W04_labels_missing_warning_dropped", "scripts/prep_warn.py",
     "        if missing:",
     "        if False:"),
    ("I01_fetch_inner_join_orphans_dropped", "scripts/prep_input.py",
     '            "FROM articles a LEFT JOIN blogs b ON b.id = a.blog_id "',
     '            "FROM articles a JOIN blogs b ON b.id = a.blog_id "'),
    ("I02_fetch_is_read_null_excluded", "scripts/prep_input.py",
     '            "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date DESC").fetchall()',
     '            "WHERE a.is_read = 0 ORDER BY a.published_date DESC").fetchall()'),
    ("I03_fetch_order_asc", "scripts/prep_input.py",
     '            "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date DESC").fetchall()',
     '            "WHERE COALESCE(a.is_read, 0) = 0 ORDER BY a.published_date ASC").fetchall()'),
    ("I04_write_input_overwrites", "scripts/prep_input.py",
     '    with open(out, "x", encoding="utf-8") as f:',
     '    with open(out, "w", encoding="utf-8") as f:'),
    ("I05_build_payload_unread_zero", "scripts/prep_input.py",
     '        "unread_count": len(articles),',
     '        "unread_count": 0,'),
    ("I06_print_config_explicit_lost", "scripts/prep_input.py",
     '    explicit = bool(cfg.get("_adapter_explicit"))   # before cleaning the service keys',
     '    explicit = False'),
    ("I07_build_payload_ignores_interests_arg", "scripts/prep_input.py",
     '        "interests": read_text(home / "interests.md") if interests is None else interests,',
     '        "interests": read_text(home / "interests.md"),'),
    ("F01_feeds_load_errors_ignored", "scripts/feeds.py",
     "    if ncfg.LOAD_ERRORS:\n        for m in ncfg.LOAD_ERRORS:",
     "    if False:\n        for m in ncfg.LOAD_ERRORS:"),
    ("F02_feeds_validate_ignored", "scripts/feeds.py",
     "    errs = ncfg.validate(cfg)\n    if errs:",
     "    errs = []\n    if errs:"),
    ("F03_feeds_fingerprint_error_rc0", "scripts/feeds.py",
     '        except ValueError as e:\n            print(f"feeds: {e}", file=sys.stderr)\n            return 2',
     '        except ValueError as e:\n            print(f"feeds: {e}", file=sys.stderr)\n            return 0'),
    ("F04_feeds_home_override_ignored", "scripts/feeds.py",
     "    return ncfg.home_dir(override or env_home())",
     "    return ncfg.home_dir(env_home())"),
    ("F05_feeds_list_mark_no_rstrip", "scripts/feeds.py",
     '            mark = "✓" if w["url"].rstrip("/") in have else "·"',
     '            mark = "✓" if w["url"] in have else "·"'),
    ("C01_wanted_string_accepted", "scripts/feeds_core.py",
     "    if not isinstance(raw, list):        # a string here is not a feed list\n        return []",
     '    if isinstance(raw, str):\n        raw = [{"url": raw}]\n    if not isinstance(raw, list):\n        return []'),
    ("C02_wanted_name_no_url_fallback", "scripts/feeds_core.py",
     '        out.append({"name": str(item.get("name") or item["url"]).strip(),',
     '        out.append({"name": str(item.get("name") or "").strip(),'),
    ("C03_tracked_no_rstrip", "scripts/feeds_core.py",
     '        out[(feed or url).rstrip("/")] = name\n        out[url.rstrip("/")] = name',
     "        out[(feed or url)] = name\n        out[url] = name"),
    ("C04_tracked_ignores_feed_url", "scripts/feeds_core.py",
     '        out[(feed or url).rstrip("/")] = name\n        out[url.rstrip("/")] = name',
     '        out[url.rstrip("/")] = name'),
    ("C05_tracked_missing_db_warns", "scripts/feeds_core.py",
     "    if not db.exists():\n        return {}",
     "    if False:\n        return {}"),
    ("C06_sync_explicit_guard_dropped", "scripts/feeds_core.py",
     '    if "_adapter_explicit" in cfg and not cfg.get("_adapter_explicit"):\n'
     '        print("feeds: `sources.adapter` не задано явно — читач за дефолтом не використовується; "\n'
     '              "впиши `sources.adapter: blogwatcher` (або `none`) у config.yaml", file=sys.stderr)\n'
     '        return 2',
     '    if False:\n        return 2'),
    ("C07_sync_apply_ignored", "scripts/feeds_core.py",
     '    if not apply:\n        print("feeds: план вище; додати — з --apply")\n        return 0',
     '    if False:\n        print("feeds: план вище; додати — з --apply")\n        return 0'),
    ("C08_sync_nonbw_rc2", "scripts/feeds_core.py",
     '        print("feeds: adapter не blogwatcher — читача немає, фіди не додаються")\n        return 0',
     '        print("feeds: adapter не blogwatcher — читача немає, фіди не додаються")\n        return 2'),
    ("C09_sync_fail_stops_early", "scripts/feeds_core.py",
     '            print(f"feeds: ! {w[\'name\']}: {type(e).__name__}: {e}", file=sys.stderr)\n            continue',
     '            print(f"feeds: ! {w[\'name\']}: {type(e).__name__}: {e}", file=sys.stderr)\n            break'),
    ("C10_autosync_false_ignored", "scripts/feeds_core.py",
     '    if not (cfg.get("feeds") or {}).get("auto_sync", True):\n        return',
     "    if False:\n        return"),
    ("C11_autosync_fingerprint_ignored", "scripts/feeds_core.py",
     "    if seen == fp:\n        return",
     "    if False:\n        return"),
    ("C12_autosync_empty_feeds_writes_state", "scripts/feeds_core.py",
     "    if not wanted(cfg):\n        return                           # no feeds — nothing to sync, nothing to write",
     "    if False:\n        return                           # no feeds — nothing to sync, nothing to write"),
    ("C13_autosync_adapter_none_not_skipped", "scripts/feeds_core.py",
     '    if str(((cfg.get("sources") or {}).get("adapter") or "blogwatcher")).lower() != "blogwatcher":\n        return                           # adapter none: no reader, no state written',
     "    if False:\n        return                           # adapter none: no reader, no state written"),
    ("R01_empty_no_path_lookup", "scripts/reader_bin.py",
     '            cand = Path(shutil.which("blogwatcher-cli") or "")',
     '            cand = Path("")'),
    ("R02_xok_dropped", "scripts/reader_bin.py",
     "        if not str(cand) or not cand.is_file() or not os.access(cand, os.X_OK):",
     "        if not str(cand) or not cand.is_file():"),
    ("R03_isfile_dropped", "scripts/reader_bin.py",
     "        if not str(cand) or not cand.is_file() or not os.access(cand, os.X_OK):",
     "        if not str(cand) or not os.access(cand, os.X_OK):"),
    ("R04_no_resolve", "scripts/reader_bin.py",
     "        return cand.resolve()",
     "        return cand"),
    ("R05_bare_name_not_which", "scripts/reader_bin.py",
     "            if os.sep not in raw and (os.altsep is None or os.altsep not in raw):",
     "            if False:"),
    ("N01_flags_explicit_any_sources_map", "scripts/news_config.py",
     '    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw',
     '    cfg["_adapter_explicit"] = isinstance(src_raw, dict)'),
    ("N02_deep_merge_flat_overwrite", "scripts/news_config.py",
     "        if isinstance(v, dict) and isinstance(dst.get(k), dict):\n            deep_merge(dst[k], v, full, prog)",
     "        if False:\n            deep_merge(dst[k], v, full, prog)"),
    ("N03_quota_seed_niche_max_zero", "scripts/news_config.py",
     '        seed.update({"min_slots": 0, "max_slots": 1, "seen_key": "seen_issue_ids"})',
     '        seed.update({"min_slots": 0, "max_slots": 0, "seen_key": "seen_issue_ids"})'),
    ("L01_stale_nonmap_fresh", "scripts/finish_life.py",
     '    if not isinstance(data, dict):\n        return f"вхід {inp.name} — не мапа ({type(data).__name__})"',
     '    if not isinstance(data, dict):\n        return ""'),
    ("L02_stale_invalid_freshness_ok", "scripts/finish_life.py",
     '    if not math.isfinite(limit) or limit <= 0:\n        return f"freshness_hours невалідний ({hours!r})"',
     '    if False:\n        return f"freshness_hours невалідний ({hours!r})"'),
    ("L03_latest_future_included", "scripts/finish_life.py",
     "        if today and d > today:\n            continue                    # a future input cannot be the archive date",
     "        if False:\n            continue"),
    ("L04_resolve_day_none_adapter_rolls", "scripts/finish_life.py",
     '    if mode != "digest" or day_arg or adapter == "none":',
     '    if mode != "digest" or day_arg:'),
    ("J01_schema_input_id_minlength_dropped", "assets/slots-input.schema.json",
     '"id": {"type": "string", "minLength": 1},',
     '"id": {"type": "string"},'),
    ("J02_schema_input_tier_enum_order", "assets/slots-input.schema.json",
     '"tier": {"enum": ["red", "niche", "yellow", "signal", "green"]},',
     '"tier": {"enum": ["red", "yellow", "niche", "signal", "green"]},'),
    ("J03_schema_input_quota_extra", "assets/slots-input.schema.json",
     '"items": {"enum": ["fx", "security", "niche"]},',
     '"items": {"enum": ["fx", "security", "niche", "other"]},'),
    ("J04_schema_input_counts_min_drift", "assets/slots-input.schema.json",
     '"articles": {"type": "integer", "minimum": 0},',
     '"articles": {"type": "integer", "minimum": 1},'),
    ("J05_schema_output_required_order", "assets/slots-output.schema.json",
     '"required": ["published", "reds", "picks", "cut", "evicted", "concession", "concession_line", "footer", "counts"],',
     '"required": ["published", "picks", "reds", "cut", "evicted", "concession", "concession_line", "footer", "counts"],'),
    ("J06_schema_output_counts_niche_missing", "assets/slots-output.schema.json",
     '"required": ["fx", "security", "niche"],',
     '"required": ["fx", "security"],'),
    ("J07_schema_output_concession_key_enum", "assets/slots-output.schema.json",
     '"key": {"enum": ["quota_cluster_cut", "fx_took_last_slot", "cap_all_red"]},',
     '"key": {"enum": ["quota_cluster_cut", "cap_all_red"]},'),
    ("J08_schema_output_footer_formula_type", "assets/slots-output.schema.json",
     '"formula": {"type": "string"}',
     '"formula": {"type": "integer"}'),
    ("E01_env_home_wrong_var", "scripts/reader_env.py",
     '    return os.environ.get("NEWS_DIGEST_HOME")',
     '    return os.environ.get("NEWS_DIGEST_HOME_OLD")'),
]


def baseline_guard():
    probe = subprocess.run([sys.executable, "-c", "import yaml"], capture_output=True, text=True)
    if probe.returncode != 0:
        sys.stderr.write("ABORT: PyYAML missing for interpreter %s\n" % sys.executable)
        sys.exit(2)
    wd = os.path.join(ROOT, "_baseline")
    if os.path.exists(wd):
        shutil.rmtree(wd)
    shutil.copytree(SRC, wd, ignore=shutil.ignore_patterns("__pycache__"))
    _overlay(wd)
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="nd_baseline_", dir=SCRATCH) as h:
        r = subprocess.run([sys.executable, "scripts/news_sim_check.py"], cwd=wd,
                           env=dict(ENV, NEWS_DIGEST_HOME=h), capture_output=True, text=True,
                           timeout=900)
    if r.returncode != 0:
        sys.stderr.write("ABORT: unmutated baseline FAILED under %s (rc=%s)\n%s\n"
                         % (sys.executable, r.returncode,
                            "\n".join(r.stderr.splitlines()[-40:])))
        sys.exit(2)
    print("BASELINE OK rc=0 in %.1fs interpreter=%s" % (time.time() - t0, sys.executable), flush=True)


def classify(rc, stderr, timed_out=False):
    if timed_out:
        return "OTHER", "timeout"
    if rc == 0:
        return "SURVIVED", ""
    lines = [ln for ln in stderr.strip().splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    if ("Traceback (most recent call last)" in stderr
            and any(re.match(r"AssertionError\b", ln) for ln in lines)):
        return "KILLED", "assert"
    m = re.match(r"([A-Za-z_][\w.]*(?:Error|Exception))\b", last)
    return "OTHER", (m.group(1) if m else (last[:160] or "rc=%s" % rc))


def run_one(item):
    name, rel, old, new = item
    wd = os.path.join(ROOT, "w_" + name)
    if os.path.exists(wd):
        shutil.rmtree(wd)
    shutil.copytree(SRC, wd, ignore=shutil.ignore_patterns("__pycache__"))
    _overlay(wd)
    sp = os.path.join(wd, rel)
    text = open(sp, encoding="utf-8").read()
    n = text.count(old)
    if n != 1:
        return {"name": name, "status": "OTHER", "reason": f"BAD_PATTERN({n})", "file": rel}
    open(sp, "w", encoding="utf-8").write(text.replace(old, new, 1))
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="nd_home_", dir=SCRATCH) as h:
        try:
            r = subprocess.run([sys.executable, "scripts/news_sim_check.py"], cwd=wd,
                               env=dict(ENV, NEWS_DIGEST_HOME=h),
                               capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            return {"name": name, "status": "OTHER", "reason": "timeout",
                    "secs": round(time.time() - t0, 1), "file": rel}
    dt = time.time() - t0
    status, reason = classify(r.returncode, r.stderr)
    tail = (r.stderr.strip().splitlines() or [""])[-1][:300]
    return {"name": name, "status": status, "reason": reason,
            "rc": r.returncode, "secs": round(dt, 1),
            "traceback": "Traceback (most recent call last)" in r.stderr, "tail": tail,
            "file": rel}


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    selarg = sys.argv[2] if len(sys.argv) > 2 else None
    if selarg == "--check":
        bad = []
        for name, rel, old, new in M:
            t = open(os.path.join(SRC, rel), encoding="utf-8").read()
            n = t.count(old)
            if n != 1 or old == new:
                bad.append((name, n))
        print("MUTANTS", len(M), "BAD", bad)
        sys.exit(1 if bad else 0)
    baseline_guard()
    todo = [m for m in M if not selarg or selarg in m[0]]
    out = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run_one, m): m for m in todo}
        for f in as_completed(futs):
            res = f.result()
            out.append(res)
            print(json.dumps(res, ensure_ascii=False), flush=True)
    out.sort(key=lambda d: d["name"])
    if not selarg:
        json.dump(out, open(os.path.join(ROOT, "results_m3.json"), "w"), ensure_ascii=False, indent=1)
    print("TOTAL", len(out), "KILLED", sum(1 for x in out if x["status"] == "KILLED"),
          "SURVIVED", sum(1 for x in out if x["status"] == "SURVIVED"),
          "OTHER", sum(1 for x in out if x["status"] not in ("KILLED", "SURVIVED")))
