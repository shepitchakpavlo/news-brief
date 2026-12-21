#!/usr/bin/env python3
"""Round-14 mutation campaign for merged news-brief: digest/config/finish modules."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "skills", "news-brief")
CONTRACT = os.path.join(REPO, "dev", "contract")
ROOT = os.path.join(REPO, "dev", "_work", "r14")
SCRATCH = tempfile.gettempdir()
ENV = dict(os.environ)


def _overlay(wd):
    """Add repo dev/contract test modules to a copied skill workdir."""
    for _f in os.listdir(CONTRACT):
        if _f.endswith(".py"):
            shutil.copy2(os.path.join(CONTRACT, _f), os.path.join(wd, "scripts", _f))
os.makedirs(ROOT, exist_ok=True)

M = [
    ("R14_D01_noargs_rc0", "scripts/digest.py",
     "        return 2\n    cmd, rest = argv[0], argv[1:]",
     "        return 0\n    cmd, rest = argv[0], argv[1:]"),
    ("R14_D02_unknown_cmd_no_guard", "scripts/digest.py",
     "    if not argv or argv[0] not in ORDER:",
     "    if not argv:"),
    ("R14_D03_select_args_dropped", "scripts/digest.py",
     "    return int(mod.main(rest) or 0)",
     "    return int(mod.main([] if cmd == \"select\" else rest) or 0)"),
    ("R14_D04_drop_nonzero_exit", "scripts/digest.py",
     "    return int(mod.main(rest) or 0)",
     "    mod.main(rest)\n    return 0"),
    ("R14_D05_order_swapped", "scripts/digest.py",
     "ORDER = (\"prep\", \"select\", \"finish\")",
     "ORDER = (\"prep\", \"finish\", \"select\")"),
    ("R14_D06_exitcodes_prep1_missing", "scripts/digest.py",
     "    \"prep\": {0: \"ok\", 1: \"db read failed\", 2: \"usage/config/input exists\"},",
     "    \"prep\": {0: \"ok\", 2: \"usage/config/input exists\"},"),
    ("R14_D07_exitcodes_finish3_to_4", "scripts/digest.py",
     "               3: \"stale/invalid/missing input (digest only)\"}",
     "               4: \"stale/invalid/missing input (digest only)\"}"),
    ("R14_D08_map_select_to_prep", "scripts/digest.py",
     "    mod = {\"prep\": prep, \"select\": slots, \"finish\": finish}[cmd]",
     "    mod = {\"prep\": prep, \"select\": prep, \"finish\": finish}[cmd]"),
    ("R14_N01_cap_zero_allowed", "scripts/news_validate.py",
     "    if not _is_int(cap) or cap < 1:",
     "    if not _is_int(cap) or cap < 0:"),
    ("R14_N02_ceiling_zero_allowed", "scripts/news_validate.py",
     "    if not _is_int(ceil) or ceil < 1:",
     "    if not _is_int(ceil) or ceil < 0:"),
    ("R14_N03_ceiling_gt_cap_allowed", "scripts/news_validate.py",
     "    elif _is_int(cap) and cap >= 1 and ceil > cap:",
     "    elif False:"),
    ("R14_N04_fresh_zero_allowed", "scripts/news_validate.py",
     "            or (isinstance(fh, float) and not math.isfinite(fh)) or fh <= 0):",
     "            or (isinstance(fh, float) and not math.isfinite(fh)) or fh < 0):"),
    ("R14_N05_fresh_bool_allowed", "scripts/news_validate.py",
     "    if (isinstance(fh, bool) or not isinstance(fh, (int, float))",
     "    if (not isinstance(fh, (int, float))"),
    ("R14_N06_lang_empty_allowed", "scripts/news_validate.py",
     "    if not isinstance(lang, str) or not lang.strip():",
     "    if not isinstance(lang, str):"),
    ("R14_N07_sections_empty_allowed", "scripts/news_validate.py",
     "    if (not isinstance(secs, list) or not secs",
     "    if (not isinstance(secs, list)"),
    ("R14_N08_sections_angle_allowed", "scripts/news_validate.py",
     "    elif any(\"<\" in s or \">\" in s for s in secs):",
     "    elif False:"),
    ("R14_N09_adapter_rss_allowed", "scripts/news_defaults.py",
     "ADAPTERS = (\"blogwatcher\", \"none\")",
     "ADAPTERS = (\"blogwatcher\", \"none\", \"rss\")"),
    ("R14_N10_secmax_mismatch_allowed", "scripts/news_validate.py",
     "            if smax != ceil:",
     "            if False:"),
    ("R14_N11_label_blank_allowed", "scripts/news_validate_feed.py",
     "        if k in labels and (not isinstance(labels[k], str) or not labels[k].strip()):",
     "        if k in labels and (not isinstance(labels[k], str)):"),
    ("R14_N12_formula_subset_allowed", "scripts/news_validate_feed.py",
     "                (set(fields) == allowed and len(fields) == len(allowed))",
     "                (set(fields) <= allowed)"),
    ("R14_N13_reason_placeholder_check_off", "scripts/news_validate_feed.py",
     "                if exact else set(fields) <= allowed)",
     "                if exact else True)"),
    ("R14_N14_broken_yaml_no_error", "scripts/news_config.py",
     "        LOAD_ERRORS.append(f\"config.yaml не парситься ({type(e).__name__}: {e}) — \"\n                           f\"виправ синтаксис; дефолти НЕ застосовано\")\n        return cfg",
     "        return cfg"),
    ("R14_N15_nonmap_root_no_error", "scripts/news_config.py",
     "        LOAD_ERRORS.append(f\"config.yaml — не мапа (отримано {type(data).__name__})\")",
     "        pass"),
    ("R14_N16_unknown_top_nowarn", "scripts/news_config.py",
     "    print(f\"{prog}: warning — невідомий ключ конфігу `{key}` (проігноровано)\",\n          file=sys.stderr)",
     "    pass"),
    ("R14_N17_adapter_not_normalized", "scripts/news_config.py",
     "    if isinstance(cfg.get(\"sources\"), dict):\n        cfg[\"sources\"][\"adapter\"] = str(cfg[\"sources\"].get(\"adapter\") or \"\").strip().lower()",
     "    pass"),
    ("R14_N18_unknown_nested_nowarn", "scripts/news_config.py",
     "                print(f\"{prog}: warning — невідомий ключ конфігу `{full}` (проігноровано)\",\n                      file=sys.stderr)",
     "                pass"),
    ("R14_N19_quota_niche_min_loose", "scripts/news_validate_quotas.py",
     "        elif name == \"niche\" and mn not in (0, 1):",
     "        elif False:"),
    ("R14_N20_quota_niche_max1_dropped", "scripts/news_validate_quotas.py",
     "        elif name == \"niche\" and mx != 1:",
     "        elif False:"),
    ("R14_N21_quota_min_gt_max_dropped", "scripts/news_validate_quotas.py",
     "        if _is_int(mn) and _is_int(mx) and mn > mx:",
     "        if False:"),
    ("R14_N22_quota_min_gt_cap_dropped", "scripts/news_validate_quotas.py",
     "            if _is_int(mn) and mn > cap:",
     "            if False:"),
    ("R14_N23_quota_max_gt_cap_dropped", "scripts/news_validate_quotas.py",
     "            if _is_int(mx) and mx > cap:",
     "            if False:"),
    ("R14_N24_delivery_tg_loose", "scripts/news_validate.py",
     "        tg_ok = (tgt.startswith(\"telegram:\")\n                 and re.fullmatch(r\"-?\\d+\", tgt[len(\"telegram:\"):].strip()) is not None)",
     "        tg_ok = (tgt.startswith(\"telegram:\")\n                 and bool(tgt[len(\"telegram:\"):].strip()))"),
    ("R14_N25_defaults_ignore_example", "scripts/news_config.py",
     "    if yaml is None or not EXAMPLE.exists():\n        return cfg",
     "    if True:\n        return cfg"),
    ("R14_N26_sqlite_ro_raw_uri", "scripts/news_util.py",
     "    return sqlite3.connect(p.as_uri() + \"?mode=ro\", uri=True)",
     "    return sqlite3.connect(\"file:\" + str(path) + \"?mode=ro\", uri=True)"),
    ("R14_N27_safe_stdio_noop", "scripts/news_util.py",
     "            stream.reconfigure(errors=\"backslashreplace\")",
     "            pass"),
    ("R14_N28_feeds_autosync_bool_dropped", "scripts/news_validate_feed.py",
     "    if not isinstance(asy, bool):",
     "    if False:"),
    ("R14_N29_version_any", "scripts/news_validate.py",
     "    if not _is_int(ver) or ver != 1:",
     "    if not _is_int(ver):"),
    ("R14_N30_labels_null_flag_dropped", "scripts/news_validate_feed.py",
     "        if labels is not None or present:",
     "        if labels is not None:"),
    ("R14_F01_stale_check_removed", "scripts/finish.py",
     "    if args.mode == \"digest\":\n        stale = stale_reason(home, day, fh, adapter or \"blogwatcher\",\n                             date_explicit=bool(args.date))\n        if stale:\n            print(f\"finish: {stale} — архів не записано, нічого не позначено \"\n                  f\"(SKILL: застарілий вхід не архівується)\", file=sys.stderr)\n            return 3                   # 3 ≠ 0: cron/watchdog must see the digest was not delivered",
     "    if False:\n        pass"),
    ("R14_F02_stale_boundary_strict", "scripts/finish_life.py",
     "    if age_h <= limit:",
     "    if age_h < limit:"),
    ("R14_F03_missing_generated_at_ok", "scripts/finish_life.py",
     "        return f\"у вході {inp.name} немає generated_at — свіжість не підтверджена\"",
     "        raw_gen = datetime.now(timezone.utc).isoformat()"),
    ("R14_F04_adapter_none_freshness_applies", "scripts/finish_life.py",
     "    if adapter == \"none\":\n        return \"\"                          # no reader — input freshness is irrelevant",
     "    if False:\n        return \"\""),
    ("R14_F05_missing_input_default_error", "scripts/finish_life.py",
     "        if not others or not date_explicit:",
     "        if not others:"),
    ("R14_F06_guard_explicit_removed", "scripts/finish_mark.py",
     "    if not explicit:\n        return None, (\"`sources.adapter` не задано явно в config.yaml — читач за дефолтом \"",
     "    if False:\n        return None, (\"`sources.adapter` не задано явно в config.yaml — читач за дефолтом \""),
    ("R14_F07_guard_dash_items_removed", "scripts/finish_mark.py",
     "    if not any(l.lstrip().startswith((\"- \", \"* \")) for l in text.splitlines()):",
     "    if False:"),
    ("R14_F08_guard_live_count_removed", "scripts/finish_mark.py",
     "        if not isinstance(i, int) or isinstance(i, bool):",
     "        if False:"),
    ("R14_F09_guard_live_ids_removed", "scripts/finish_mark.py",
     "    if not ids:\n        return None, (\"архів не цитує жодного URL статті входу — схоже, це не дайджест \"\n                      \"цього прогону; нічого не позначено\")",
     "    if False:\n        pass"),
    ("R14_F10_mode_guard_removed", "scripts/finish.py",
     "    if args.mode != \"digest\":\n        print(f\"read пропущено: режим {args.mode} — черга читача не змінюється\", file=sys.stderr)\n        return 0",
     "    if False:\n        pass"),
    ("R14_F11_archive_overwrite_allowed", "scripts/finish.py",
     "with open(dst, \"x\", encoding=\"utf-8\") as f:   # never overwrite an archive",
     "with open(dst, \"w\", encoding=\"utf-8\") as f:   # never overwrite an archive"),
    ("R14_F12_midnight_rollover_dropped", "scripts/finish_life.py",
     "    return latest\n",
     "    return day\n"),
    ("R14_F13_state_written_by_finish", "scripts/finish.py",
     "    print(f\"архів: {dst} ({len(text)} симв.)\")",
     "    (arch / \"state.json\").write_text(json.dumps({\"seen_topics\": []}), encoding=\"utf-8\")\n    print(f\"архів: {dst} ({len(text)} симв.)\")"),
    ("R14_F14_guard_adapter_bw_removed", "scripts/finish_mark.py",
     "    if ad != \"blogwatcher\":",
     "    if False:"),
    ("R14_F15_guard_missing_unread_ids_removed", "scripts/finish_mark.py",
     "            unread = {r[0] for r in con.execute(\n                f\"SELECT id FROM articles WHERE COALESCE(is_read, 0) = 0 AND id IN ({q})\", ids)}",
     "            unread = set(ids)"),
    ("R14_F16_readall_before_archive", "scripts/finish.py",
     "    try:\n        dst = _write_archive(arch, day, text)",
     "    if not args.no_read_all and args.mode == \"digest\":\n        mark(home, day, text, src, explicit, bw, db)\n    try:\n        dst = _write_archive(arch, day, text)"),
    ("R14_F17_guard_missing_unread_count_removed", "scripts/finish_mark.py",
     "    ids = sorted({a[\"id\"] for a in articles\n                  if str(a.get(\"url\") or \"\").strip()\n                  and normalize_url(str(a.get(\"url\") or \"\")) in cited})",
     "    ids = sorted({a[\"id\"] for a in articles})"),
]

def baseline_guard():
    probe = subprocess.run([sys.executable, "-c", "import yaml"], capture_output=True, text=True)
    if probe.returncode != 0:
        sys.stderr.write(f"ABORT: PyYAML missing for interpreter {sys.executable}\n")
        sys.exit(2)
    wd = os.path.join(ROOT, "_baseline_r14")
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
        sys.stderr.write("ABORT: unmutated baseline FAILED under interpreter %s (rc=%s)\n%s\n"
                         % (sys.executable, r.returncode, "\n".join(r.stderr.splitlines()[-40:])))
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
    wd = os.path.join(ROOT, "w_r14_" + name)
    if os.path.exists(wd):
        shutil.rmtree(wd)
    shutil.copytree(SRC, wd, ignore=shutil.ignore_patterns("__pycache__"))
    _overlay(wd)
    p = os.path.join(wd, rel)
    text = open(p, encoding="utf-8").read()
    n = text.count(old)
    if n != 1:
        return {"name": name, "status": "OTHER", "reason": f"BAD_PATTERN({n})", "file": rel}
    open(p, "w", encoding="utf-8").write(text.replace(old, new, 1))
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
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    selarg = sys.argv[2] if len(sys.argv) > 2 else None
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
        json.dump(out, open(os.path.join(ROOT, "results_r14.json"), "w"), ensure_ascii=False, indent=1)
    print("TOTAL", len(out), "KILLED", sum(1 for x in out if x["status"] == "KILLED"),
          "SURVIVED", sum(1 for x in out if x["status"] == "SURVIVED"),
          "OTHER", sum(1 for x in out if x["status"] not in ("KILLED", "SURVIVED")))
