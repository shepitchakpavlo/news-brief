#!/usr/bin/env python3
"""Mutation campaign for merged news-brief slots modules (scratch copies only)."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(REPO, "skills", "news-brief")
CONTRACT = os.path.join(REPO, "dev", "contract")
ROOT = os.path.join(REPO, "dev", "_work", "slots")
SCRATCH = tempfile.gettempdir()
ENV = dict(os.environ)


def _overlay(wd):
    """Add repo dev/contract test modules to a copied skill workdir."""
    for _f in os.listdir(CONTRACT):
        if _f.endswith(".py"):
            shutil.copy2(os.path.join(CONTRACT, _f), os.path.join(wd, "scripts", _f))
os.makedirs(ROOT, exist_ok=True)

M = [
    ("M01_quota_match_no_lowercase", "scripts/slots_core.py",
     "hay = f\"{title or ''} {tags or ''}\".lower()",
     "hay = f\"{title or ''} {tags or ''}\""),
    ("M02_quota_match_drop_strip_empty", "scripts/slots_core.py",
     "return any(str(p).strip().lower() in hay for p in pattern or [] if str(p).strip())",
     "return any(str(p).lower() in hay for p in pattern or [])"),
    ("M03_quota_match_title_only", "scripts/slots_core.py",
     "hay = f\"{title or ''} {tags or ''}\".lower()",
     "hay = f\"{title or ''}\".lower()"),
    ("M04_flags_red_keeps_niche", "scripts/slots_core.py",
     "    if red:\n        q.discard(\"niche\")                 # niche is the 🟡+ level, never a 🔴 cut case\n",
     ""),
    ("M05_flags_niche_without_config", "scripts/slots_core.py",
     "    if niche_cfg is None:                  # 🟡+ level exists only when quotas.niche is configured\n        q.discard(\"niche\")\n    elif cand.get(\"tier\") == \"niche\":",
     "    if cand.get(\"tier\") == \"niche\":"),
    ("M06_flags_tier_niche_even_unconfigured", "scripts/slots_core.py",
     "    if niche_cfg is None:                  # 🟡+ level exists only when quotas.niche is configured\n        q.discard(\"niche\")\n    elif cand.get(\"tier\") == \"niche\":",
     "    if niche_cfg is None:                  # 🟡+ level exists only when quotas.niche is configured\n        q.discard(\"niche\")\n    if cand.get(\"tier\") == \"niche\":"),
    ("M07_flags_explicit_quota_unfiltered", "scripts/slots_core.py",
     "        q = set(cand.get(\"quota\") or []) & set(QUOTA_NAMES)",
     "        q = set(cand.get(\"quota\") or [])"),
    ("M08_weakest_rank_before_tier", "scripts/slots_core.py",
     "return max(ids, key=lambda i: (TIER_RANK[by_id[i][\"tier\"]], rank[i]))",
     "return max(ids, key=lambda i: (rank[i], TIER_RANK[by_id[i][\"tier\"]]))"),
    ("M09_weakest_min_not_max", "scripts/slots_core.py",
     "return max(ids, key=lambda i: (TIER_RANK[by_id[i][\"tier\"]], rank[i]))",
     "return min(ids, key=lambda i: (TIER_RANK[by_id[i][\"tier\"]], rank[i]))"),
    ("M10_weakest_rank_reversed", "scripts/slots_core.py",
     "return max(ids, key=lambda i: (TIER_RANK[by_id[i][\"tier\"]], rank[i]))",
     "return max(ids, key=lambda i: (TIER_RANK[by_id[i][\"tier\"]], -rank[i]))"),
    ("M11_cap_zero_allowed", "scripts/slots_select.py",
     "if cap < 1 or ceiling < 0:",
     "if cap < 0 or ceiling < 0:"),
    ("M12_ceiling_zero_rejected", "scripts/slots_select.py",
     "if cap < 1 or ceiling < 0:",
     "if cap < 1 or ceiling < 1:"),
    ("M13_fx_max_no_cap_clamp", "scripts/slots_select.py",
     "fx_max = min(_int_or(fx_cfg.get(\"max_slots\"), cap), cap)",
     "fx_max = _int_or(fx_cfg.get(\"max_slots\"), cap)"),
    ("M14_niche_max_default_zero", "scripts/slots_select.py",
     "niche_max = min(_int_or(niche_cfg.get(\"max_slots\"), 1), cap) if niche_cfg else 1",
     "niche_max = min(_int_or(niche_cfg.get(\"max_slots\"), 1), cap) if niche_cfg else 0"),
    ("M15_niche_min_default_one", "scripts/slots_select.py",
     "\"niche\": _int_or(niche_cfg.get(\"min_slots\"), 0) if niche_cfg else 0}",
     "\"niche\": _int_or(niche_cfg.get(\"min_slots\"), 0) if niche_cfg else 1}"),
    ("M16_fx_min_default_zero", "scripts/slots_select.py",
     "mins = {\"fx\": _int_or(fx_cfg.get(\"min_slots\"), 1),",
     "mins = {\"fx\": _int_or(fx_cfg.get(\"min_slots\"), 0),"),
    ("M17_sec_min_default_zero", "scripts/slots_select.py",
     "\"security\": _int_or(sec_cfg.get(\"min_slots\"), 1),",
     "\"security\": _int_or(sec_cfg.get(\"min_slots\"), 0),"),
    ("M18_guard_off_by_one_short", "scripts/slots_select.py",
     "guard_cut = reds[cap:]",
     "guard_cut = reds[cap - 1:]"),
    ("M19_guard_dropped", "scripts/slots_select.py",
     "guard_cut = reds[cap:]",
     "guard_cut = []"),
    ("M20_sec_ceiling_off_by_one_short", "scripts/slots_select.py",
     "ceil_cut = [c for c in reds if \"security\" in c[\"_q\"]][ceiling:]",
     "ceil_cut = [c for c in reds if \"security\" in c[\"_q\"]][ceiling - 1:]"),
    ("M21_sec_ceiling_dropped", "scripts/slots_select.py",
     "ceil_cut = [c for c in reds if \"security\" in c[\"_q\"]][ceiling:]",
     "ceil_cut = []"),
    ("M22_fx_ceiling_off_by_one_long", "scripts/slots_select.py",
     "fx_cut = [c for c in reds if \"fx\" in c[\"_q\"]][fx_max:]",
     "fx_cut = [c for c in reds if \"fx\" in c[\"_q\"]][fx_max + 1:]"),
    ("M23_fx_ceiling_dropped", "scripts/slots_select.py",
     "fx_cut = [c for c in reds if \"fx\" in c[\"_q\"]][fx_max:]",
     "fx_cut = []"),
    ("M24_refill_ceiling_off_by_one", "scripts/slots_select.py",
     "if any(n in c[\"_q\"] and used[n] >= limits[n] for n in QUOTA_NAMES):",
     "if any(n in c[\"_q\"] and used[n] > limits[n] for n in QUOTA_NAMES):"),
    ("M25_refill_checks_security_only", "scripts/slots_select.py",
     "if any(n in c[\"_q\"] and used[n] >= limits[n] for n in QUOTA_NAMES):",
     "if any(n in c[\"_q\"] and used[n] >= limits[n] for n in (\"security\",)):"),
    ("M26_refill_allows_cut_ids", "scripts/slots_select.py",
     "        if c[\"tier\"] == \"red\" or c[\"id\"] in cut_ids:\n            continue",
     "        if c[\"tier\"] == \"red\":\n            continue"),
    ("M27_refill_over_cap", "scripts/slots_select.py",
     "        if len(picks) >= free:\n            break",
     "        if len(picks) > free:\n            break"),
    ("M28_refill_underfill", "scripts/slots_select.py",
     "        if len(picks) >= free:\n            break",
     "        if len(picks) >= free - 1:\n            break"),
    ("M29_fx_pool_drops_security_only", "scripts/slots_quota.py",
     "        if qname == \"fx\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]],\n                    [c for c in picks if \"security\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]\n                     and \"niche\" not in c[\"_q\"]]]",
     "        if qname == \"fx\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]]]"),
    ("M30_fx_pool_precedence_swapped", "scripts/slots_quota.py",
     "        if qname == \"fx\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]],\n                    [c for c in picks if \"security\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]\n                     and \"niche\" not in c[\"_q\"]]]",
     "        if qname == \"fx\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"security\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]\n                     and \"niche\" not in c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]]]"),
    ("M31_sec_pool_drops_niche", "scripts/slots_quota.py",
     "        if qname == \"security\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]]]",
     "        if qname == \"security\":\n            return [[c for c in picks if not c[\"_q\"]]]"),
    ("M32_sec_pool_precedence_swapped", "scripts/slots_quota.py",
     "        if qname == \"security\":\n            return [[c for c in picks if not c[\"_q\"]],\n                    [c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]]]",
     "        if qname == \"security\":\n            return [[c for c in picks if \"niche\" in c[\"_q\"] and \"fx\" not in c[\"_q\"]],\n                    [c for c in picks if not c[\"_q\"]]]"),
    ("M33_niche_pool_evicts_niche", "scripts/slots_quota.py",
     "return [[c for c in picks if not c[\"_q\"]]]      # niche: ordinary victim only",
     "return [[c for c in picks if \"fx\" not in c[\"_q\"] and \"security\" not in c[\"_q\"]]]"),
    ("M34_caps_strict_lt", "scripts/slots_quota.py",
     "return all(new[n] <= self.limits[n] for n in QUOTA_NAMES)",
     "return all(new[n] < self.limits[n] for n in QUOTA_NAMES)"),
    ("M35_caps_no_victim_decrement", "scripts/slots_quota.py",
     "            for n in victim[\"_q\"]:\n                new[n] -= 1",
     "            for n in victim[\"_q\"]:\n                new[n] -= 0"),
    ("M36_caps_no_target_increment", "scripts/slots_quota.py",
     "        for n in target[\"_q\"]:\n            new[n] += 1",
     "        for n in target[\"_q\"]:\n            new[n] += 0"),
    ("M37_place_free_slot_off_by_one", "scripts/slots_quota.py",
     "if self.cap - len(reds) - len(picks) > 0 and self._caps_ok(target):",
     "if self.cap - len(reds) - len(picks) >= 0 and self._caps_ok(target):"),
    ("M38_place_free_slot_ignores_caps", "scripts/slots_quota.py",
     "if self.cap - len(reds) - len(picks) > 0 and self._caps_ok(target):",
     "if self.cap - len(reds) - len(picks) > 0:"),
    ("M39_place_allows_same_quota_victim", "scripts/slots_quota.py",
     "pool = [c for c in pool if c[\"id\"] != target[\"id\"] and qname not in c[\"_q\"]]",
     "pool = [c for c in pool if c[\"id\"] != target[\"id\"]]"),
    ("M40_place_strongest_victim_first", "scripts/slots_quota.py",
     "pool.sort(key=lambda c: (TIER_RANK[c[\"tier\"]], c[\"_rank\"]), reverse=True)",
     "pool.sort(key=lambda c: (TIER_RANK[c[\"tier\"]], c[\"_rank\"]), reverse=False)"),
    ("M41_raise_quota_allows_cut", "scripts/slots_quota.py",
     "            cands = [c for c in self.items\n                     if qname in c[\"_q\"] and c[\"tier\"] != \"red\"\n                     and c[\"id\"] not in self.cut_ids and c[\"id\"] not in self.evicted_ids\n                     and c[\"id\"] not in self.published_ids]",
     "            cands = [c for c in self.items\n                     if qname in c[\"_q\"] and c[\"tier\"] != \"red\"\n                     and c[\"id\"] not in self.evicted_ids\n                     and c[\"id\"] not in self.published_ids]"),
    ("M42_raise_quota_allows_evicted", "scripts/slots_quota.py",
     "            cands = [c for c in self.items\n                     if qname in c[\"_q\"] and c[\"tier\"] != \"red\"\n                     and c[\"id\"] not in self.cut_ids and c[\"id\"] not in self.evicted_ids\n                     and c[\"id\"] not in self.published_ids]",
     "            cands = [c for c in self.items\n                     if qname in c[\"_q\"] and c[\"tier\"] != \"red\"\n                     and c[\"id\"] not in self.cut_ids\n                     and c[\"id\"] not in self.published_ids]"),
    ("M44_fx_displaced_security_never", "scripts/slots_select.py",
     "fx_displaced_security = any(\"security\" in v[\"_q\"] for v in fx_displaced)",
     "fx_displaced_security = False"),
    ("M45_cap_all_red_off_by_one_first", "scripts/slots_select.py",
     "    if eng.cur[\"fx\"] < min(mins[\"fx\"], limits[\"fx\"]) and fx_all and not picks \\\n            and len(reds) >= cap:",
     "    if eng.cur[\"fx\"] < min(mins[\"fx\"], limits[\"fx\"]) and fx_all and not picks \\\n            and len(reds) > cap:"),
    ("M46_cap_all_red_off_by_one_sec", "scripts/slots_select.py",
     "elif sec_cands and not picks and len(reds) >= cap:",
     "elif sec_cands and not picks and len(reds) > cap:"),
    ("M47_quota_cut_includes_fx_ceiling", "scripts/slots_select.py",
     "    quota_red_cut = [c for c in cut if (\"security\" in c[\"_q\"] or \"fx\" in c[\"_q\"])\n                     and (c[\"id\"] in guard_ids or c[\"id\"] in ceil_ids)]",
     "    quota_red_cut = [c for c in cut if (\"security\" in c[\"_q\"] or \"fx\" in c[\"_q\"])]"),
    ("M48_reason_always_ceiling", "scripts/slots_select.py",
     "reason_key = \"cap-guard\" if any(c[\"id\"] in guard_ids for c in quota_red_cut) else \"ceiling_reason\"",
     "reason_key = \"ceiling_reason\""),
    ("M49_concession_precedence_yield_first", "scripts/slots_select.py",
     "    if quota_red_cut:\n        reason_key = \"cap-guard\" if any(c[\"id\"] in guard_ids for c in quota_red_cut) else \"ceiling_reason\"\n        concession = {\"key\": \"quota_cluster_cut\", \"reason_key\": reason_key}\n    elif sec_yielded:\n        concession = {\"key\": \"fx_took_last_slot\"}",
     "    if sec_yielded:\n        concession = {\"key\": \"fx_took_last_slot\"}\n    elif quota_red_cut:\n        reason_key = \"cap-guard\" if any(c[\"id\"] in guard_ids for c in quota_red_cut) else \"ceiling_reason\"\n        concession = {\"key\": \"quota_cluster_cut\", \"reason_key\": reason_key}"),
    ("M50_counts_y_default_len", "scripts/slots_result.py",
     "y = counts.get(\"articles\", k)",
     "y = counts.get(\"articles\", k + 1)"),
    ("M51_counts_k_ignores_given", "scripts/slots_result.py",
     "k = counts.get(\"clusters\", n_items)",
     "k = n_items"),
    ("M52_footer_zmx_from_k", "scripts/slots_result.py",
     "footer = {\"X\": x, \"K\": k, \"Y\": y, \"Z\": z, \"Z_minus_X\": z - x}",
     "footer = {\"X\": x, \"K\": k, \"Y\": y, \"Z\": z, \"Z_minus_X\": k - x}"),
    ("M53_footer_x_picks_only", "scripts/slots_result.py",
     "x = len(published)",
     "x = len(picks)"),
    ("M56_main_no_config_defaults_dropped", "scripts/slots.py",
     "else _default_config())",
     "else {})"),
    ("M57_quota_type_validation_dropped", "scripts/slots_select.py",
     "        if \"quota\" in c:\n            if (not isinstance(c[\"quota\"], list)\n                    or any(not isinstance(q, str) for q in c[\"quota\"])):\n                raise ValueError(f\"candidate {c.get('id')!r}: `quota` must be a list of quota names\")\n            unknown = [q for q in c[\"quota\"] if q not in QUOTA_NAMES]\n            if unknown:\n                raise ValueError(f\"candidate {c.get('id')!r}: unknown quota name(s) \"\n                                 f\"{unknown!r} (allowed: {', '.join(QUOTA_NAMES)})\")",
     "        pass  # mutant: quota validation dropped"),
]

def baseline_guard():
    """Unmutated suite MUST pass under the exact interpreter/env used for mutants; abort otherwise."""
    probe = subprocess.run([sys.executable, "-c", "import yaml"], capture_output=True, text=True)
    if probe.returncode != 0:
        sys.stderr.write(f"ABORT: PyYAML (module `yaml`) missing for interpreter {sys.executable}: "
                         f"{(probe.stderr.strip().splitlines() or [''])[-1]}\n")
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
        sys.stderr.write("ABORT: unmutated baseline FAILED under interpreter %s (rc=%s) — "
                         "not running mutants.\n--- stderr tail ---\n%s\n"
                         % (sys.executable, r.returncode, "\n".join(r.stderr.splitlines()[-40:])))
        sys.exit(2)
    print("BASELINE OK rc=0 in %.1fs interpreter=%s" % (time.time() - t0, sys.executable), flush=True)


def classify(rc, stderr, timed_out=False):
    """KILLED only for an AssertionError raised by a check module; else OTHER."""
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
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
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
        json.dump(out, open(os.path.join(ROOT, "results_slots.json"), "w"), ensure_ascii=False, indent=1)
    print("TOTAL", len(out), "KILLED", sum(1 for x in out if x["status"] == "KILLED"),
          "SURVIVED", sum(1 for x in out if x["status"] == "SURVIVED"),
          "OTHER", sum(1 for x in out if x["status"] not in ("KILLED", "SURVIVED")))
