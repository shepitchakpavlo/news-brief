#!/usr/bin/env python3
"""Round-M3 mutation campaign: previously uncovered files (prep/feeds/reader/config-flag/finish_life/schema)."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "skills", "news-brief")
CONTRACT = os.path.join(REPO, "dev", "contract")
ROOT = os.path.join(REPO, "dev", "_work", "m4")
SCRATCH = tempfile.gettempdir()
ENV = dict(os.environ)


def _overlay(wd):
    """Add repo dev/contract test modules to a copied skill workdir."""
    for _f in os.listdir(CONTRACT):
        if _f.endswith(".py"):
            shutil.copy2(os.path.join(CONTRACT, _f), os.path.join(wd, "scripts", _f))
os.makedirs(ROOT, exist_ok=True)
M = [tuple(x) for x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mutants_m4.json"), encoding="utf-8"))]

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


TARGETS = {
    "digest.py": "news_check_m4_slots.py", "slots.py": "news_check_m4_slots.py",
    "slots_core.py": "news_check_m4_slots.py", "slots_select.py": "news_check_m4_slots.py",
    "slots_quota.py": "news_check_m4_slots.py", "slots_result.py": "news_check_m4_slots.py",
    "prep.py": "news_check_m4_prep.py", "prep_input.py": "news_check_m4_prep.py",
    "prep_scan.py": "news_check_m4_prep.py", "prep_warn.py": "news_check_m4_prep.py",
    "reader_bin.py": "news_check_m4_prep.py",
    "news_config.py": "news_check_m4_cfg.py", "news_defaults.py": "news_check_m4_cfg.py",
    "news_validate.py": "news_check_m4_cfg.py", "news_validate_feed.py": "news_check_m4_cfg.py",
    "news_validate_quotas.py": "news_check_m4_cfg.py", "news_util.py": "news_check_m4_cfg.py",
    "reader_env.py": "news_check_m4_cfg.py",
    "finish.py": "news_check_m4_finish.py", "finish_life.py": "news_check_m4_finish.py",
    "finish_mark.py": "news_check_m4_finish.py",
    "feeds.py": "news_check_m4_feeds.py", "feeds_core.py": "news_check_m4_feeds.py",
}


def _run(wd, args, h, timeout):
    return subprocess.run([sys.executable] + args, cwd=wd,
                          env=dict(ENV, NEWS_DIGEST_HOME=h),
                          capture_output=True, text=True, timeout=timeout)


def run_one(item):
    name, rel, old, new, op = item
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
    tgt = TARGETS.get(os.path.basename(rel))
    via = "target" if tgt else "light"
    with tempfile.TemporaryDirectory(prefix="nd_home_", dir=SCRATCH) as h:
        try:
            if tgt:
                r = _run(wd, ["scripts/" + tgt], h, 120)
                if r.returncode == 0:
                    via = "light"
                    r = _run(wd, ["scripts/news_sim_check.py", "--light"], h, 300)
            else:
                r = _run(wd, ["scripts/news_sim_check.py", "--light"], h, 300)
        except subprocess.TimeoutExpired:
            return {"name": name, "status": "OTHER", "reason": "timeout",
                    "secs": round(time.time() - t0, 1), "file": rel}
    dt = time.time() - t0
    status, reason = classify(r.returncode, r.stderr)
    tail = (r.stderr.strip().splitlines() or [""])[-1][:300]
    return {"name": name, "status": status, "reason": reason, "op": op,
            "rc": r.returncode, "secs": round(dt, 1), "via": via,
            "traceback": "Traceback (most recent call last)" in r.stderr, "tail": tail,
            "file": rel}


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    selarg = sys.argv[2] if len(sys.argv) > 2 else None
    if selarg == "--check":
        bad = []
        for name, rel, old, new, op in M:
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
        json.dump(out, open(os.path.join(ROOT, "results_m4.json"), "w"), ensure_ascii=False, indent=1)
    print("TOTAL", len(out), "KILLED", sum(1 for x in out if x["status"] == "KILLED"),
          "SURVIVED", sum(1 for x in out if x["status"] == "SURVIVED"),
          "OTHER", sum(1 for x in out if x["status"] not in ("KILLED", "SURVIVED")))
