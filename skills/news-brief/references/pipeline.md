# Pipeline

## Pipeline

Never call `web_extract` blindly on every unread article.

1. **Collect**: load all candidates from the chosen adapter (never pre-truncate `articles` before scoring).
2. **Cluster & triage (headline + summary + source)**:
   - Cluster by EVENT, not by headline string: same entity + same number/date + same event verb = one cluster. Headlines in different languages describing one event are ONE cluster (titles never match textually — match on entity+fact, not on tokens).
   - Keep 1 canonical URL per cluster: primary source (official body, first-hand statement, tier-1 agency) > quality outlet > aggregator.
   - Event trajectory (fall, then rebound; rate spike, then pullback): one cluster, one item. Put the start of the event and the CURRENT state in `labels.fact`; URL = the latest state. Never publish two items for two states of one story.
   - Drop obvious exclusions (the exclusions block in `interests.md`, `-` lines in `feedback.md`), clickbait, weak-consequence items. If a theme sits in exclusions but an active interest explicitly pulls it, the ACTIVE INTEREST wins — publish it. A `-` rule still overrides both (precedence 2).
   - Rank surviving clusters by impact:
     - **🔴 High**: direct practical impact on this user (money, taxes, law, work, safety, connectivity, critical tools).
     - **🟡 Medium**: systemic shift (regulation, budget, sanctions, negotiations, power/market shift).
     - **🟢 Trend**: long-horizon trend or actionable release.
     - **🟣 Signal / Re-check**: out-of-profile major signal (`🧪`) or excluded-topic re-check (`🔁`).
   - **Elevated 🟡+ level**: exists only when `quotas.niche` is configured; sits above ordinary 🟡, below any 🔴.
   - **Tie-break inside one tier**: (a) impact on the user's money / work / safety, (b) freshness (newer first), (c) number of independent sources. Money-type changes (rates, tariffs, salaries, law) outrank a one-off event of the same tier.
   - **Deterministic ranked order**: sort every cluster by tier (🔴 → 🟡+ → 🟡 → `🧪`/`🔁` → 🟢), then apply the tie-break. Two different numbers, never interchangeable: **"top"** = the first `cap` clusters of THIS order — a RANKING boundary, not the published list (after the step-4 cuts and refill, fewer of them, or clusters pulled later, may occupy the slots); **verification candidates** = `cap + 2` of THIS order = "top" plus the 2 highest-ranked borderline clusters.
3. **Verify finalists**: `web_extract` (batches of ≤ 5 URLs) ONLY on the `cap + 2` verification candidates — nothing beyond that; borderline ambiguous-headline items count INSIDE `cap + 2`, never in addition. Sole exception: the step-4 refill item — verified **one item per freed slot**, so up to as many extra verifications as there were freed slots, each one only when its slot is actually being filled, never speculatively. The headline must match the body: if the body contradicts it (wrong actor, dropped qualifier, narrower claim), rewrite the headline to the body's fact or drop the item.
   - **Fallback ladder when `web_extract` fails or returns boilerplate** (error on all URLs, 2 failed attempts, or the extracted text is the site's nav menu rather than the story): **(1) `web_search`** with the exact headline + domain — the snippet then counts as the body; **(2) still unconfirmed** → keep the impact tier from step 2 (the badge reflects impact, not confidence — it is NOT lowered), mark the item with `labels.unverified` right after the badge, and never write a categorical `labels.fact` — phrase it as "per the source …". Never fetch a URL with raw HTTP from Bash or scripts.
   - Drop anything whose body contradicts the headline beyond repair, or lacks substance.
   - **Ukrainian news CMS pages** (`epravda.com.ua`, `pravda.com.ua`, `bbc.com/ukrainian`): `web_extract` succeeds but returns the section-menu boilerplate ("All sections…", "Sections…") as the top of the body, not the lede. Detect it — the extracted text starts with a menu, not the story's first fact — and get the lede from a `web_search` for the exact headline + domain (the snippet counts as the body; if still unconfirmed, mark `labels.unverified`); never paste the nav block into `labels.fact`.
4. **Trim to cap**: apply the Slot Budget below, then cut to `cap` (unless an inline override).
