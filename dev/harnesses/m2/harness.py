#!/usr/bin/env python3
"""Round-M2 mutation campaign: merged-only code (finish read path, config reader, digest)."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "skills", "news-brief")
CONTRACT = os.path.join(REPO, "dev", "contract")
ROOT = os.path.join(REPO, "dev", "_work", "m2")
SCRATCH = tempfile.gettempdir()
ENV = dict(os.environ)


def _overlay(wd):
    """Add repo dev/contract test modules to a copied skill workdir."""
    for _f in os.listdir(CONTRACT):
        if _f.endswith(".py"):
            shutil.copy2(os.path.join(CONTRACT, _f), os.path.join(wd, "scripts", _f))
os.makedirs(ROOT, exist_ok=True)

M = [
    ("X01_mark_db_arg_suffix", "scripts/finish_mark.py",
     'r = subprocess.run([str(bw), "--db", str(db), "read", str(i)],',
     'r = subprocess.run([str(bw), "--db", str(db) + ".unused", "read", str(i)],'),
    ("X02_mark_no_unread_skip", "scripts/finish_mark.py",
     "    for i in ids:\n        if i not in unread:\n            continue",
     "    for i in ids:\n        if False:\n            continue"),
    ("X03_mark_skipped_zero", "scripts/finish_mark.py",
     "    skipped = sum(1 for i in ids if i not in unread)",
     "    skipped = 0"),
    ("X04_mark_marked_not_counted", "scripts/finish_mark.py",
     "            if r.returncode == 0:\n                marked += 1",
     "            if r.returncode == 0:\n                pass"),
    ("X05_mark_abort_on_fail", "scripts/finish_mark.py",
     "                failed += 1\n                tail =",
     "                failed += 1\n                break\n                tail ="),
    ("X06_mark_return_zero", "scripts/finish_mark.py",
     "    return 1 if failed else 0",
     "    return 0"),
    ("X07_mark_return_one_on_marked", "scripts/finish_mark.py",
     "    return 1 if failed else 0",
     "    return 1 if marked else 0"),
    ("X08_mark_no_urls_check", "scripts/finish_mark.py",
     '    if not urls:\n        return None, "у вході немає URL статей — немає з чим звірити архів"',
     '    if False:\n        return None, "у вході немає URL статей — немає з чим звірити архів"'),
    ("X09_mark_urls_includes_empty", "scripts/finish_mark.py",
     '    urls = {str(a.get("url") or "").strip() for a in articles} - {""}',
     '    urls = {str(a.get("url") or "").strip() for a in articles}'),
    ("X10_mark_citation_ignored", "scripts/finish_mark.py",
     '    ids = sorted({a["id"] for a in articles\n'
     '                  if str(a.get("url") or "").strip()\n'
     '                  and normalize_url(str(a.get("url") or "")) in cited})',
     '    ids = sorted({a["id"] for a in articles\n'
     '                  if str(a.get("url") or "").strip()})'),
    ("X11_mark_ids_reversed", "scripts/finish_mark.py",
     '    ids = sorted({a["id"] for a in articles\n'
     '                  if str(a.get("url") or "").strip()\n'
     '                  and normalize_url(str(a.get("url") or "")) in cited})',
     '    ids = sorted({a["id"] for a in articles\n'
     '                  if str(a.get("url") or "").strip()\n'
     '                  and normalize_url(str(a.get("url") or "")) in cited}, reverse=True)'),
    ("X12_mark_bw_fixed_name", "scripts/finish_mark.py",
     'r = subprocess.run([str(bw), "--db", str(db), "read", str(i)],',
     'r = subprocess.run(["bw", "--db", str(db), "read", str(i)],'),
    ("X13_mark_unread_predicate_inverted", "scripts/finish_mark.py",
     'f"SELECT id FROM articles WHERE COALESCE(is_read, 0) = 0 AND id IN ({q})", ids)}',
     'f"SELECT id FROM articles WHERE COALESCE(is_read, 0) = 1 AND id IN ({q})", ids)}'),
    ("X14_finish_whitespace_digest_allowed", "scripts/finish.py",
     "    if not text.strip():",
     "    if not text:"),
    ("X15_finish_date_check_removed", "scripts/finish.py",
     "    if args.date is not None and not valid_day(args.date):",
     "    if False:"),
    ("X16_finish_date_explicit_always", "scripts/finish.py",
     "                             date_explicit=bool(args.date))",
     "                             date_explicit=True)"),
    ("X17_finish_archive_two_names_only", "scripts/finish.py",
     '    names = [f"{day}.md", f"{day}-{stamp}.md"] + [f"{day}-{stamp}-{i}.md" for i in range(1, 1000)]',
     '    names = [f"{day}.md", f"{day}-{stamp}.md"]'),
    ("X18_finish_print_config_broken_rc0", "scripts/finish.py",
     "        return 2 if broken_cfg else 0",
     "        return 0"),
    ("X19_finish_archive_fail_rc0", "scripts/finish.py",
     '        print(f"finish: архів не записано ({arch}): {e}", file=sys.stderr)\n        return 2',
     '        print(f"finish: архів не записано ({arch}): {e}", file=sys.stderr)\n        return 0'),
    ("X20_finish_no_read_all_ignored", "scripts/finish.py",
     "    if args.no_read_all:\n        return 0",
     "    if False:\n        return 0"),
    ("X21_finish_mark_explicit_forced", "scripts/finish.py",
     "    return mark(home, day, text, src, explicit, bw, db)",
     "    return mark(home, day, text, src, True, bw, db)"),
    ("X22_life_naive_tz_dropped", "scripts/finish_life.py",
     "    if gen.tzinfo is None:\n        gen = gen.replace(tzinfo=timezone.utc)",
     "    if False:\n        gen = gen.replace(tzinfo=timezone.utc)"),
    ("X23_life_consumed_check_dropped", "scripts/finish_life.py",
     '    if (cache / f"{latest}.md").exists() or any(cache.glob(f"{latest}-*.md")):\n'
     '        return day                      # archive exists — input consumed; do not shift',
     '    if False:\n        return day'),
    ("X24_life_latest_eq_today", "scripts/finish_life.py",
     "    if latest != yesterday:",
     "    if latest != today:"),
    ("X25_life_dayarg_ignored", "scripts/finish_life.py",
     '    if mode != "digest" or day_arg or adapter == "none":',
     '    if mode != "digest" or adapter == "none":'),
    ("X26_life_mode_ignored", "scripts/finish_life.py",
     '    if mode != "digest" or day_arg or adapter == "none":',
     '    if day_arg or adapter == "none":'),
    ("X27_life_missing_cfg_explicit_true", "scripts/finish_life.py",
     '        cfg["_adapter_explicit"] = False',
     '        cfg["_adapter_explicit"] = True'),
    ("X28_life_validate_errs_ignored", "scripts/finish_life.py",
     "    errs += ncfg.validate(cfg)",
     "    errs += []"),
    ("X29_cfg_home_env_ignored", "scripts/news_config.py",
     "    raw = override or env_home() or DEFAULT_HOME",
     "    raw = override or DEFAULT_HOME"),
    ("X30_cfg_home_override_ignored", "scripts/news_config.py",
     "    raw = override or env_home() or DEFAULT_HOME",
     "    raw = env_home() or DEFAULT_HOME"),
    ("X31_cfg_home_default_dropped", "scripts/news_config.py",
     "    raw = override or env_home() or DEFAULT_HOME",
     '    raw = override or env_home() or ""'),
    ("X32_cfg_explicit_always_true", "scripts/news_config.py",
     '    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw',
     '    cfg["_adapter_explicit"] = True'),
    ("X33_cfg_explicit_always_false", "scripts/news_config.py",
     '    cfg["_adapter_explicit"] = isinstance(src_raw, dict) and "adapter" in src_raw',
     '    cfg["_adapter_explicit"] = False'),
    ("X34_cfg_comment_only_error", "scripts/news_config.py",
     '    if data is None and all(not ln.strip() or ln.lstrip().startswith("#")\n'
     '                            for ln in text.splitlines()):\n        data = {}',
     '    if False:\n        data = {}'),
    ("X35_cfg_missing_file_error", "scripts/news_config.py",
     '    if not path.exists():\n        if yaml is not None:\n'
     '            print(f"{prog}: конфіг {path} відсутній — дефолти (див. references/setup.md, режим init)",\n'
     '                  file=sys.stderr)\n        return cfg',
     '    if not path.exists():\n        LOAD_ERRORS.append("missing config.yaml")\n        return cfg'),
    ("X36_cfg_resolve_nonmap_defaults", "scripts/news_config.py",
     '    if not isinstance(data, dict):\n'
     '        raise ValueError(f"config.yaml — не мапа (отримано {type(data).__name__})")',
     '    if not isinstance(data, dict):\n        data = {}'),
    ("X37_cfg_valid_day_iso_dropped", "scripts/news_config.py",
     "            and _date_ok(s))",
     "            and True)"),
    ("X38_cfg_yaml_missing_silent", "scripts/news_config.py",
     "    if yaml is None:\n        LOAD_ERRORS.append(yaml_missing_msg())\n        return cfg",
     "    if yaml is None:\n        return cfg"),
    ("X39_digest_lifecycle_read_all", "scripts/digest.py",
     'LIFECYCLE = ("prep", "select", "DELIVER", "finish:archive+read-by-id", "STATE:cache/state.json")',
     'LIFECYCLE = ("prep", "select", "DELIVER", "finish:read-all", "STATE:cache/state.json")'),
    ("X40_digest_select_exitcode_3", "scripts/digest.py",
     '    "select": {0: "ok", 2: "bad input/config"},',
     '    "select": {0: "ok", 3: "bad input/config"},'),
    ("X41_digest_safe_stdio_dropped", "scripts/digest.py",
     "    news_config.safe_stdio()",
     "    pass"),
    ("X42_digest_finish_maps_prep", "scripts/digest.py",
     '    mod = {"prep": prep, "select": slots, "finish": finish}[cmd]',
     '    mod = {"prep": prep, "select": slots, "finish": prep}[cmd]'),
    ("X43_digest_bogus_cmd_rc0", "scripts/digest.py",
     "              file=sys.stderr)\n        return 2\n    cmd, rest = argv[0], argv[1:]",
     "              file=sys.stderr)\n        return 0\n    cmd, rest = argv[0], argv[1:]"),
    ("X44_digest_finish3_desc_read_all", "scripts/digest.py",
     '               3: "stale/invalid/missing input (digest only)"}',
     '               3: "read-all"}'),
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
        json.dump(out, open(os.path.join(ROOT, "results_m2.json"), "w"), ensure_ascii=False, indent=1)
    print("TOTAL", len(out), "KILLED", sum(1 for x in out if x["status"] == "KILLED"),
          "SURVIVED", sum(1 for x in out if x["status"] == "SURVIVED"),
          "OTHER", sum(1 for x in out if x["status"] not in ("KILLED", "SURVIVED")))
