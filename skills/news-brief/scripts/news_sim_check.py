"""Self-check for the news-brief slot arithmetic. READ-ONLY wrt all state.

Runs the three canonical scenarios (A: cap=14 with 13 red + FX; B: cap=15 with
17 red and >3 security; C: FX red cluster cut by the cap guard) against the
rules in ../SKILL.md and asserts the invariants: no cut cluster is ever
republished, the security ceiling binds the refill too, and exactly one
footer concession line fires.

Run:  python3 news_sim_check.py [--cap N] [--ceiling N] [--report PATH]
  `--cap` (default 15) is the canonical cap: scenario A runs at cap−1, B/C at cap.
  `--ceiling` (default 3) is the security ceiling used by every scenario.
  `--report PATH` writes a markdown report; PATH must be inside the temp directory
  (`tempfile.gettempdir()`), symlinks and existing files are refused, and the file is
  created exclusively (never overwritten), else exit 2.
  Replaying the SAME input under different parameters must move X or the concession
  line — that metamorphic check fails loudly if the numbers ever get hardcoded again.
Exit 0 = every assert passed. Non-zero = the rules and the wording drifted apart (2 = bad --report).
Synthetic tiers/ranks on purpose — checks the arithmetic, not the step-2 ranking heuristic.
"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from news_sim_lib import I, TIER_RANK, ARTICLE_COUNT

SECTIONS = ["Laws & Government", "Politics", "Technology & AI",
            "Tech & Jobs", "World", None]  # None = 🧪/🔁 bucket


LINE_CAP = "FX/security quota conceded: cap is all 🔴"
LINE_FX = "security quota conceded: FX took the last slot"
LINE_CUT = ("FX/security quota conceded: quota 🔴 cluster was cut "
            "({reason})")


def _report_dest(ap, raw: str) -> str:
    """Validate --report: temp dir only, no symlinks, never an existing file."""
    import tempfile
    from pathlib import Path
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    try:
        if p.is_symlink():
            ap.error(f"--report refuses symlinks: {raw}")
        rp = p.resolve()
        root = Path(tempfile.gettempdir()).resolve()
        if not (rp == root or root in rp.parents):
            ap.error(f"--report must be inside the temp directory ({tempfile.gettempdir()}) "
                     f"(got {raw})")
        if rp.exists():
            ap.error(f"--report refuses to overwrite an existing file: {raw}")
        if not rp.parent.is_dir() or rp.name in ("", ".", ".."):
            ap.error(f"--report parent directory does not exist: {raw}")
        return str(rp)
    except OSError as e:
        ap.error(f"--report path is not usable ({e}): {raw}")
    raise SystemExit(2)


def _cli():
    import argparse
    ap = argparse.ArgumentParser(description="news-brief slot budget: scenarios A/B/C + cap/ceiling metamorphic check.")
    ap.add_argument("--cap", type=int, default=15,
                    help="canonical cap: A is computed at cap−1, B/C at cap (default 15)")
    ap.add_argument("--ceiling", type=int, default=3, help="security ceiling (default 3)")
    ap.add_argument("--report", help="write the markdown report to a new file inside the temp dir only")
    a = ap.parse_args()
    if a.cap < 2:
        ap.error("--cap must be ≥ 2 (scenario A is cap−1)")
    if a.ceiling < 0:
        ap.error("--ceiling must be ≥ 0")
    if a.report:
        a.report = _report_dest(ap, a.report)
    return a


ARGS = _cli()
CAP, CEIL = ARGS.cap, ARGS.ceiling
CANONICAL = (CAP, CEIL) == (15, 3)       # the exact scenario numbers are checked on defaults only


def weakest_of(picks):
    """Slot Budget (eviction order) eviction order, weakest first: 🟢 -> 🧪/🔁 -> 🟡 -> 🟡+.
    Within a tier `picks` keeps rank order, so the LOWEST rank is the LARGEST index —
    that one goes first (`-index` inverted this and evicted the strongest)."""
    return max(picks, key=lambda i: (TIER_RANK[I[i]["tier"]], picks.index(i)))


def plan(cap, order, ceiling=3):
    """Apply Slot Budget (fill order, cap guard, ceiling), Slot Budget (refill) (refill), Output Format (footer) (concession)."""
    reds = [i for i in order if I[i]["tier"] == "red"]
    guard_cut = reds[cap:]
    reds = reds[:cap]
    sec_reds = [i for i in reds if I[i]["sec"]]
    ceil_cut = sec_reds[ceiling:]
    reds = [i for i in reds if i not in ceil_cut]
    cut = guard_cut + ceil_cut
    free = cap - len(reds)
    # Slot Budget (refill) refill honours the Slot Budget (security ceiling) ceiling: once the published set holds
    # `ceiling` security clusters a security candidate is skipped (never pulled in) — the next non-security takes the slot.
    pool, sec_used = [], len([i for i in reds if I[i]["sec"]])
    for i in order:
        if len(pool) >= free:
            break
        if I[i]["tier"] == "red" or i in cut:
            continue
        if I[i]["sec"] and sec_used >= ceiling:
            continue
        pool.append(i)
        sec_used += I[i]["sec"]
    picks = pool[:free]
    free -= len(picks)                    # slots the refill already took are no longer free
    fx_all = [i for i in order if I[i]["fx"] and i not in cut]
    sec_all = [i for i in order if I[i]["sec"] and I[i]["tier"] != "red" and i not in cut]
    evicted = []                      # what evict() actually removed — the only basis for "evicted"

    def evict(target):
        if not picks:
            return False
        weakest = weakest_of(picks)
        picks.remove(weakest)
        picks.append(target)
        evicted.append(weakest)
        return True

    conceded = None
    fx_took_last = False

    def occupy(target) -> bool:
        """Occupy a free non-🔴 slot, or evict the weakest; False — impossible.

        The old version only called evict(), and evict() returns False with no picks — so
        the quota candidate was lost exactly when the slot was free.
        """
        nonlocal free
        if free > 0:
            picks.append(target)
            free -= 1
            return True
        return evict(target)

    # FX quota: ≥ min_slots against non-🔴 eviction; arbiter FX > security
    if fx_all and not any(i in reds or i in picks for i in fx_all):
        if occupy(fx_all[0]):
            fx_took_last = free == 0
        else:
            conceded = conceded or LINE_CAP
    # security quota: the same guarantee, but the ceiling is a hard limit; when competing
    # for the last slot it is security that yields (the arbiter), not the one higher in rank
    sec_yielded = False
    if sec_all and not any(i in reds or i in picks for i in sec_all):
        sec_taken = len([i for i in reds + picks if I[i]["sec"]])
        if sec_taken >= ceiling:
            pass                              # over the ceiling — not a concession
        elif free > 0:
            picks.append(sec_all[0])
            free -= 1
        elif any(I[i]["fx"] for i in picks):
            sec_yielded = True                # FX > security
        elif not evict(sec_all[0]):
            sec_yielded = True

    # Output Format (concession line) concession lines — case (iii) wins if a quota's own 🔴 cluster was cut
    quota_red_cut = [i for i in cut if I[i]["sec"] or I[i]["fx"]]
    line = None
    if quota_red_cut:
        why = "cap-guard" if any(i in guard_cut for i in quota_red_cut) else f"security ceiling ≤{ceiling}"
        line = LINE_CUT.format(reason=why)
    elif sec_yielded:
        line = LINE_FX
    elif free == 0 and len(reds) == cap:
        line = LINE_CAP
    if line == LINE_FX:                   # Output Format (concession line) case (i) only when FX took that slot by Slot Budget (FX quota + arbiter)
        assert fx_took_last, "line 2 without an FX eviction"

    published = reds + picks
    X = len(published)
    Z = len(order)                        # `order` IS the post-exclusion ranked list
    assert X <= Z, (X, Z)
    assert len(set(order)) == len(order), "duplicate cluster inflates Z"
    assert not any(i in published for i in cut), "cut red came back via refill"
    evicted_js = [i for i in evicted if I[i]["tier"] == "js"]
    assert not any(i in published for i in evicted), "an evicted item is still published"
    sec_count = sum(1 for i in published if I[i]["sec"])
    assert sec_count <= ceiling, ("Slot Budget (security ceiling) security ceiling broken", sec_count)
    return dict(cap=cap, reds=reds, picks=picks, cut=cut, X=X, Z=Z, line=line,
                evicted=evicted, evicted_js=evicted_js,
                js_skipped=[i for i in order if I[i]["tier"] == "js"
                            and i not in published and i not in evicted],
                free=free)


def emit(run, Y, K, title, notes):
    out = [f"### {title}", ""]
    out += [f"- {n}" for n in notes] + [""]
    out.append(f"**Slots:** cap={run['cap']} · 🔴 {len(run['reds'])} · non-🔴 {len(run['picks'])}"
               f" · free after cuts {run['free']} · cut 🔴 {len(run['cut'])}")
    out.append("")
    out.append("**Selected items (tier → item → section):**")
    out.append("")
    badge = {"red": "🔴", "js": "🟡+", "yellow": "🟡", "purple": "🧪/🔁", "green": "🟢"}
    pub0 = sorted(run["reds"] + run["picks"],
                  key=lambda i: (TIER_RANK[I[i]["tier"]], (run["reds"] + run["picks"]).index(i)))
    for n, i in enumerate(pub0, 1):
        it = I[i]
        tag = "🔁" if i == "crypto" else ("🧪" if it["tier"] == "purple" else badge[it["tier"]])
        extra = " [security]" if it["sec"] else (" [FX]" if it["fx"] else "")
        out.append(f"{n}. {tag} {it['headline']} — *{it['section'] or '🧪/🔁'}*{extra}")
    if run["cut"]:
        out += ["", "**Cut (never returned by the refill):** " +
                "; ".join(f"{'🔴'}{'[sec]' if I[i]['sec'] else ''}{'[FX]' if I[i]['fx'] else ''} {I[i]['headline']}"
                          for i in run["cut"])]
    if run["evicted_js"]:
        out += ["", "**Evicted by the FX quota (Slot Budget (FX quota + arbiter), eviction step 4):** " +
                "; ".join(I[i]["headline"] for i in run["evicted_js"])]
    if run["js_skipped"]:
        out += ["", f"**JS did not fit the slots (free slots {run['free']}, "
                f"no eviction happened — evict() was never called):** " +
                "; ".join(I[i]["headline"] for i in run["js_skipped"])]
    out += ["", "**Digest text:**", "", "```markdown", "**News digest · 2026-11-16**", ""]
    order_pub = run["reds"] + run["picks"]
    for sec in SECTIONS:
        items = [i for i in order_pub if (I[i]["section"] or None) == sec]
        if not items:
            continue
        head = {"Laws & Government": "**Laws & Government**",
                "Politics": "**Politics**", "Technology & AI": "**Technology & AI**",
                "Tech & Jobs": "**Tech & Jobs**", "World": "**World**",
                None: "**🧪 Off-profile / 🔁 Re-check**"}[sec]
        out.append(head)
        for i in items:
            it = I[i]
            tag = "🔁" if i == "crypto" else ("🧪" if it["tier"] == "purple" else badge[it["tier"]])
            out.append(f"- {tag} **{it['headline']}** — **Fact:** {it['fact']}")
            out.append(f"  ⏱ {it['date']} · 🔗 [{it['source']}]({it['url']})")
            out.append(f"  **So what?** {it['so_what']}")
        out.append("")
    out.append(f"_selected {run['X']} of {K} clusters (from {Y} articles; relevant clusters {run['Z']}; "
               f"dropped {run['Z'] - run['X']})_")
    if run["line"]:
        out.append(run["line"])
    out += ["```", "", f"**Footer (line 1):** `selected {run['X']} of {K} clusters (from {Y} articles; "
            f"relevant clusters {run['Z']}; dropped {run['Z'] - run['X']})`",
            f"**Footer (line 2, Output Format (concession line)):** `{run['line']}`" if run["line"] else
            "**Footer (line 2, Output Format (concession line)):** none — no quota conceded", ""]
    assert run["X"] <= run["Z"] <= K <= Y, (run["X"], run["Z"], K, Y)
    return out


A_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu",
           "js", "estonia", "credit45", "uforce", "burnout", "pope", "crypto", "gemini", "starship"]
B_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu", "oleina", "oil",
           "trade", "storm",
           "js", "estonia", "uforce", "burnout", "ai_base", "nvidia", "pope", "crypto",
           "gemini", "starship"]
C_order = ["energy", "kerch", "sanctions", "border", "airalert", "microsoft", "openaccess",
           "flights", "starlink", "donbas", "transport", "customs", "nabu", "storm", "trade",
           "aid8",
           "js", "uforce", "burnout", "pope", "crypto", "gemini"]

rep = ["# news-brief simulation — report (no state change)", "",
       f"Parameters of this run: `--cap {CAP}` (A is computed at {CAP - 1}, B/C at {CAP}), "
       f"`--ceiling {CEIL}`. The numbers in the descriptions below are canonical (14/15, ceiling 3); "
       "with other parameters see the “Slots” block of each scenario — it always reflects the current run.", "",
       "Input: a synthetic set built into `news_sim_lib.py`; no data directory is read.", "",
       "**State was not changed:** the reader's `read`/`send` verbs were not called, cron jobs were not edited, "
       "nothing was written outside the scratch directory, `state.json` was not created, "
       "`finish.py`/`prep.py` were not run.", "",
       "## Simulation boundary (what exactly is modelled)", "",
       "1. **Tier distribution is synthetic.** The set in `news_sim_lib.py` is built to give the distributions "
       "needed for scenarios A/B/C (13/17/16 🔴, an FX candidate, 4 security items, slot shortage). Tiers, "
       "sections and rank positions are assigned by hand to test the mechanics, not taken from a real input.",
       "2. **The body was not extracted.** `web_extract` (step 3, Pipeline step 3) was not run: `Fact:` is phrased from the headline "
       "and the data the headline already carries. So the `⚠️ not verified` marker (Pipeline step 3 (fallback ladder)) is not present — in a real "
       "run it would be on items without a confirmed body.",
       "3. **Y/K in the footer:** `Y` is the size of the synthetic set, `K` and `Z` are clusters of the same set; "
       "dedup of real articles is not performed.",
       "4. **Freshness (Finalizing (freshness)):** `generated_at` is older than 12 h — in a real run that is a publishing blocker. "
       "Here it does not block: nothing is delivered or archived.",
       "5. **The ranking is supplied as a ready list — the ranking heuristic (step 2) is NOT computed.** "
       "In the scenarios of this file these are lists already ordered by descending rank, "
       "assembled by hand. The harness checks only the slot-budget mechanics on a given order, "
       "not the selection and sorting itself, so the scenarios do not prove that a real ranker would produce "
       "the same order.",
       "6. **Z = `len(order)`:** the ranked list has already passed topic exclusion (step 1), there is no separate "
       "filtering in the harness, so `Z` is taken from the length of this list "
       "(`assert len(set(order)) == len(order)` — the only thing that can break Z is a duplicate cluster) "
       "and `dropped = Z − X` is computed from it rather than set by hand. **Re-audit: two vacuous "
       "asserts were removed and replaced.** `assert Z == len([i for i in order if i in I])` and "
       "`assert set(evicted_js) <= set(evicted)` were tautologies (`Z` is already `len(order)`; "
       "`evicted_js` is already a filter of `evicted`). Instead: `len(set(order)) == len(order)` "
       "(a duplicate cluster in the rank) and `not any(i in published for i in evicted)` "
       "(an evicted item cannot stay in the digest).",
       "7. **All security candidates obey the ≤3 ceiling, non-🔴 included:** in scenario B the refill "
       "skips 🟡 “Estonia” — the 4th security cluster, with the ceiling already taken by three 🔴 security items — "
       "and takes the next non-security candidate 🟡 UFORCE. The rule: Slot Budget (security ceiling) (the ≤3 ceiling is unconditional) + Slot Budget (refill) "
       "(it binds the refill too). The harness enforces this with a filter in `plan()` and the invariant "
       "`assert sec_count <= ceiling` (`--ceiling`, default 3) in every scenario.", ""]

Y_ART = ARTICLE_COUNT or 253      # Y in the footer: from the input, otherwise an estimate of the set
AP = plan(CAP - 1, A_order, CEIL)
BP = plan(CAP, B_order, CEIL)
CP = plan(CAP, C_order, CEIL)

# --- scenario D: FX > security arbiter ----------------------------------------------
# cap=2, one 🔴, exactly one free non-🔴 slot, and in the queue security stands ABOVE FX.
# The winner must be decided by the arbiter, not by rank position: FX takes the slot, security yields.
D_order = ["border", "estonia", "credit45"]
DP = plan(2, D_order, CEIL)
assert "credit45" in DP["picks"], ("arbiter did not fire: FX did not take the slot", DP["picks"])
assert "estonia" not in DP["picks"], ("security displaced FX although the arbiter is FX > security", DP["picks"])
assert DP["line"] == LINE_FX, ("footer line 2 was not set after the security concession", DP["line"])

# --- metamorphic check: the same input under different cap/ceiling must move X/line -------------
# If the parameters ever get hardcoded again, all signatures coincide and the check fails.
META = [(CAP, CEIL), (max(CAP // 2, 1), CEIL), (max(CAP // 3, 1), max(CEIL // 3, 0)), (CAP, 0)]
sigs = {}
for c, cl in dict.fromkeys(META):
    sigs[(c, cl)] = tuple((r["X"], r["line"]) for r in
                          (plan(max(c - 1, 1), A_order, cl), plan(c, B_order, cl), plan(c, C_order, cl)))
if len(set(sigs.values())) < 2:
    print("METAMORPHIC: cap/ceiling do not move X/line — the numbers are hardcoded, not parameters", file=sys.stderr)
    for k, v in sigs.items():
        print(f"  cap={k[0]} ceiling={k[1]}: {v}", file=sys.stderr)
    sys.exit(1)
# The other side of the same check: X never exceeds the cap it was computed under.
assert all(x <= c for (c, _), sig in sigs.items() for x, _ in sig), "X exceeded cap"

# --- self-checks (Slot Budget (eviction order) tie-break + scenario invariants) ------------------------
assert weakest_of(["uforce", "burnout", "ai_base"]) == "ai_base"   # same tier: last rank goes first
assert weakest_of(["burnout", "ai_base"]) == "ai_base"
assert weakest_of(["credit45", "js"]) == "credit45"               # 🟡 weaker than 🟡+ (rank 2 > 1)
assert weakest_of(["gemini", "crypto"]) == "gemini"                # 🟢 weakest of all

# Slot Budget (security ceiling) ceiling holds in EVERY scenario and EVERY parameter set, refill included
assert all(sum(1 for i in s["reds"] + s["picks"] if I[i]["sec"]) <= CEIL for s in (AP, BP, CP))
if CANONICAL:
    assert (AP["X"], len(AP["cut"]), AP["evicted_js"]) == (14, 0, ["js"])
    assert AP["line"] is None                 # security hit the ≤3 ceiling, no concession
    assert any(I[i]["fx"] for i in AP["picks"])
    _cut_ceil = LINE_CUT.format(reason=f"security ceiling ≤{CEIL}")
    _cut_guard = LINE_CUT.format(reason="cap-guard")
    assert (BP["X"], len(BP["cut"])) == (15, 4) and BP["line"] == _cut_ceil
    assert (CP["X"], len(CP["cut"]), CP["evicted"]) == (15, 1, [])
    assert CP["evicted_js"] == [] and CP["js_skipped"] == ["js"] and CP["line"] == _cut_guard
    assert [sum(1 for i in s["reds"] + s["picks"] if I[i]["sec"]) for s in (AP, BP, CP)] == [3, 3, 3]
    assert BP["picks"] == ["js", "uforce"]    # the 4th security candidate is skipped by refill
    assert "estonia" not in BP["picks"]

rep += [f"## Scenario A — cap={CAP - 1}, 13🔴 (3 of them security) + FX: FX takes the slot, no footer line 2", ""]
rep += [f"- Input (synthetic): 13 🔴, 3 of them security; 1 free non-🔴 slot.",
        f"- Candidates for the 14th slot: 🟡+ “{I['js']['headline']}”, FX candidate 🟡 "
        f"“{I['credit45']['headline']}” and security 🟡 “{I['estonia']['headline']}”.",
        "- Mechanics: the cap-guard is not needed (`#🔴 13 ≤ 14`), the ≤3 ceiling does not cut a 🟡 security item (3 security 🔴 — "
        "exactly at the ceiling), `free = 14 − 13 = 1`. By default the slot goes to the 🟡+ JS item, but the FX quota evicts exactly "
        "it (Slot Budget (FX quota + arbiter): FX evicts any non-🔴, 🟡+ included; eviction step 4) and takes the last "
        "free non-🔴 slot.",
        "- **Note (fixed after the audit):** the security 🟡 “Estonia” got no slot **not because of the "
        "FX > security arbiter**. All security clusters, non-🔴 included, obey the ≤3 ceiling (Slot Budget (security ceiling)), and three "
        "security 🔴 already hold all 3 places: “Estonia” is the 4th security cluster and had no right to a slot "
        "regardless of who took the 14th. The rule is unchanged — this is correct behaviour "
        "(Slot Budget (security ceiling): the ≤3 ceiling is “hard in every case, without conditions”; Slot Budget (refill): the same for the refill).",
        "- So footer line 2 (`security quota conceded: FX took the last slot`) is **not printed** here: "
        "security did not concede — it hit the ≤3 ceiling; FX got its slot, hence there is no concession "
        "(Output Format (concession line): the line is added only “if a quota conceded”).",
        "- The harness pins this with an assert: `line == LINE_FX` is possible only when `evict()` was actually called by "
        "the FX candidate and it took the last slot (`fx_took_last`), while the security concession decision additionally "
        "checks the remaining ceiling (`sec_taken < 3`).",
        "- JS was evicted by the FX quota itself — a separate line in the “Evicted” block; this is not a security concession.",
        "- Note on K/Z: clusters of the modelled set only.",
        "- SKILL.md: Slot Budget (slot budget, fill order), Slot Budget (security ceiling) (the ≤3 security ceiling as a hard limit), "
        "Slot Budget (FX quota + arbiter) (FX quota + arbiter), Slot Budget (eviction order) eviction step (4), Output Format (footer formula) (footer formula), Output Format (concession line) (no line 2)."]
rep += [""] + emit(AP, Y_ART, len(A_order), "Text and footer A", []) + [""]

rep += [f"## Scenario B — cap={CAP}, 17🔴 (>3 security): refill from non-🔴, cut 🔴 never return", ""]
rep += ["- Input (synthetic): 17 🔴, 5 of them security; 10 non-🔴 candidates.",
        "- Mechanics: the cap-guard cuts 17 → 15 (lowest by tie-break: the trade deal, the storm) → the ≤3 ceiling (Slot Budget (security ceiling)) cuts 2 more "
        "security 🔴 (oil infrastructure, the “Oleina” plant) → 13 🔴 remain, `free = 2`.",
        "- Refill (Slot Budget (refill)): the first free slot takes the 🟡+ JS item; the second — **not** 🟡 Estonia: it is the 4th security "
        "cluster, and the ≤3 ceiling binds the refill too (Slot Budget (security ceiling) + Slot Budget (refill)), so the harness skips it and takes the next "
        "non-security candidate — 🟡 UFORCE. Total security items in the digest: exactly 3. None of the 4 cut 🔴 "
        "returns to the digest (checked by an assert in the harness).",
        "- Footer line 3: the security ceiling cut security-quota 🔴 clusters — the concession is recorded even though "
        "the refill filled the freed slots (Output Format (concession line)).",
        "- SKILL.md: Slot Budget (fill order), Slot Budget (security ceiling) (the ≤3 security ceiling — a hard limit, it cuts 🔴 too), "
        "Slot Budget (cap guard) (step 4, case b: the ceiling cuts excess security 🔴 even at `#🔴 ≤ cap`; the cap-guard is case a), "
        "Slot Budget (refill) (refill + the ≤3 ceiling binds the refill + cut 🔴 may not return), Output Format (footer formula) (formula), Output Format (concession line) line 3."]
rep += [""] + emit(BP, Y_ART, len(B_order), "Text and footer B", []) + [""]

rep += ["## Scenario C — the cut FX-🔴 cluster: footer line 3, JS did not fit the slots", ""]
rep += ["- Input (synthetic): 16 🔴, 1 of them FX-🔴 (the €8bn tranche, lowest by tie-break), "
        "3 security, 6 non-🔴.",
        "- Mechanics: the cap-guard cuts 16 → 15 and cuts exactly the FX-🔴 (smallest direct wallet impact, "
        "oldest, fewest independent sources). The ≤3 ceiling does not fire (3 security). "
        "`free = 0` → the refill has nowhere to go; the digest is 15 🔴.",
        "- **Note (fixed after the audit):** `evict()` was **not called at all** in this run — "
        "the FX quota had nothing to evict (0 free slots, all 15 taken by 🔴, and the 🔴 quota does not evict). "
        "JS “JavaScript Weekly” simply did not fit the slots; the previous version of the report wrongly said “Evicted "
        "by the FX quota”. The harness now derives evictions only from the actual `evicted` list, which "
        "`evict()` itself fills.",
        "- Footer line 3: the FX quota lost its own 🔴 cluster to the cap-guard. The variant “cap is all 🔴” "
        "(case ii) is not used: the more precise cause is a cut cluster of a quota (case iii), and Output Format (concession line) requires "
        "exactly one line.",
        "- SKILL.md: Slot Budget (eviction order) (two and only two cases of 🔴 cutting), Slot Budget (cap guard) (the cap-guard cuts the lowest 🔴), "
        "Slot Budget (refill) (the refill does not return what was cut), Output Format (footer formula) (formula), Output Format (concession line) line 3 (stays valid "
        "even if the refill had filled the slot)."]
rep += [""] + emit(CP, Y_ART, len(C_order), "Text and footer C", []) + [""]

report = "\n".join(rep)
if ARGS.report:                       # destination already validated by _report_dest
    dest = ARGS.report
    try:
        with open(dest, "x", encoding="utf-8") as fh:   # exclusive create — never overwrites
            fh.write(report)
    except OSError as e:
        print(f"report: cannot create {dest}: {e}", file=sys.stderr)
        sys.exit(2)
    print("report:", dest)
print("params: cap", CAP, "ceiling", CEIL, "| canonical asserts:", CANONICAL,
      "| metamorphic signatures:", len(set(sigs.values())), "of", len(sigs))
print("A:", AP["X"], "reds", len(AP["reds"]), "| line:", AP["line"])
print("B:", BP["X"], "reds", len(BP["reds"]), "cut", BP["cut"], "picks", BP["picks"], "| line:", BP["line"])
print("C:", CP["X"], "reds", len(CP["reds"]), "cut", CP["cut"], "| line:", CP["line"])
print("bytes:", len(report))
