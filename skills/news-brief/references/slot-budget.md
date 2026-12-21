# Slot Budget

**Single owner of the policy: `scripts/slots.py`** (`slots_core.py`, `slots_select.py`, `slots_quota.py`, `slots_result.py`). The published compact self-check `scripts/news_sim_check.py` asserts core scenarios and invariants through the executable implementation; the full seeded fuzz and differential suite lives in the repo's dev tooling (not bundled). This file describes the contract; the arithmetic lives only in code.

## Input / output

Schemas: `assets/slots-input.schema.json`, `assets/slots-output.schema.json`.

Input JSON — candidate order is the agent's ranked order; the script never ranks, clusters or fetches:

```json
{"candidates": [{"id": "c1", "tier": "red|niche|yellow|signal|green",
   "title": "<canonical title>", "tags": "<canonical categories>",
   "section": "<configured section>", "quota": ["fx"]}],
 "counts": {"articles": 128, "clusters": 20, "relevant": 15}}
```

- `id`: non-empty string, unique. `tier`: one of the five values above (`signal` = shared 🧪/🔁 level).
- `quota`: optional explicit list; overrides pattern membership; only `fx`/`security`/`niche` (unknown name or non-list → exit 2). Without it, membership = case-insensitive substring of trimmed `quotas.<name>.pattern` strings in `title + tags`. `niche` is the 🟡+ level: only non-🔴 candidates can be niche members; FX/security membership applies to every tier.
- `counts`: `Y` input articles, `K` clusters after dedup, `Z` clusters surviving exclusion filtering PLUS every out-of-profile/re-check candidate supplied in `candidates` (counted whether or not it is published — `counts` never influences selection). Omitted cascade: `K = len(candidates)`, `Y = K`, `Z = K`. Integers ≥ 0; `X ≤ Z ≤ K ≤ Y` else exit 2.
- `config`: `--config config.yaml` or embedded `config`; neither → `$NEWS_DIGEST_HOME/config.yaml` if it exists, else example defaults. Invalid config/placeholders → exit 2.

Output: `published`, `reds`, `picks`, `cut`, `evicted`, `concession` (`{key, reason_key}` or null), `concession_line`, `footer {X,K,Y,Z,Z_minus_X,formula}`, `counts {security,fx,niche}`. `published` is the final set (≤ `cap`); `footer` and `concession_line` are the only footer numbers/wording the agent may use.

## Policy

- `cap` alone is the budget: every section — profile and `🧪`/`🔁` — draws from the same slots; no section is guaranteed or reserved a slot. Candidate-level quotas are the only protection. `🧪` ≤ 1 and `🔁` ≤ 1 are maximums, never entitlements.
- Fill order: 🔴 → 🟡+ → 🟡 → `signal` (🧪/🔁 shared level) → 🟢. Eviction order is the mirror: 🟢 → signal → ordinary 🟡 → 🟡+.
- `quotas.fx` / `quotas.security` hold `min_slots` against non-🔴 eviction; all three quotas are hard-capped on the final digest (`security_ceiling`; `quotas.fx.max_slots`; `quotas.niche.max_slots` = 1), checked after every red cut, refill and guarantee insertion. `quotas.arbiter: fx_over_security` decides FX vs security for the last contested slot, and only that.
- `quotas.niche` (🟡+) takes at most 1 item; its `min_slots` (0 or 1) holds against ordinary non-🔴 eviction, and it yields to a core quota only after every ordinary non-quota victim is gone (quota-vs-quota, no footer line). A niche item is only offered when the issue is new (state dedup: `references/output-format.md`).
- A 🔴 is cut only by, in this order: (a) cap guard (`#🔴 > cap`), (b) security ceiling, (c) FX ceiling. Cut clusters never return via refill; an evicted cluster never returns in the same run. Refill honours all three ceilings and moves to the next eligible non-🔴 item. Ceilings skip a candidate rather than exceed themselves (a guarantee does too, even when the candidate belongs to several quotas); the FX ceiling is never a concession.
- Guarantee victim pools, in priority order: FX may evict ordinary (no-quota) picks, then niche-flagged non-FX picks (including security+niche), then security-only picks; security may evict ordinary, then niche-only picks (non-FX, non-security); niche may evict ordinary picks only. Within a pool the weakest victim goes first: weakest tier (green → signal → yellow → niche), then lowest rank; 🔴 and same-quota picks are never victims.
- Concession line: exactly one, rendered from `labels.footer.*`; precedence `quota_cluster_cut` (cap-guard or security-ceiling reason) > `fx_took_last_slot` > `cap_all_red`. Nothing conceded → no line. `fx_took_last_slot` / `cap_all_red` require a contested slot; `fx_took_last_slot` requires FX as the actual blocker; `cap_all_red` covers an unmet FX or security guarantee on an all-🔴 digest (no picks); a niche-only miss never yields a line; other hard caps are not concessions.
- **Invariants** (asserted in `scripts/news_sim_check.py` and in the dev fuzz/diff suite): `X ≤ Z ≤ K ≤ Y`, `dropped = Z − X`, `X ≤ cap`; `published = reds + picks`, no duplicates; no cut/evicted id is published; `counts.security ≤ security_ceiling`, `counts.fx ≤ quotas.fx.max_slots`, `counts.niche ≤ max_slots`; every quota with a surviving candidate holds ≥ `min_slots` (no avoidable miss); at most one concession line; full formula placeholders are exactly `{X}`, `{K}`, `{Y}`, `{Z}`, `{Z_minus_X}`.

## Placement

- 🟡+/niche and security items go to the section matching their topic; if none fits, to the FIRST configured section.
- For `tier: "signal"` put the `labels.sections.out_of_profile` / `labels.sections.recheck` heading in `section`; these render after the configured sections.
