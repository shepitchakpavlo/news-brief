---
name: news-brief
description: 'Use for news briefs: read, filter, tune; marks queue read.'
version: 3.4.0
author: Hermes
license: MIT
allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [News, Digest, Cron, RSS, Filtering, Research]
    related_skills: [blogwatcher, rss-feeds]
---

# News Brief

Read, cluster, verify, and format a news brief from tracked feeds, direct RSS/Atom URLs, web search, or user-supplied links. **No personal data lives in this skill**: the profile, the rules, the numbers and the paths come from the user's data directory, resolved below.

**Disclosure — queue effect**: after a `digest` is delivered, `scripts/finish.py` archives it and (by default) runs the reader's `read-all --yes`, marking the entire reader queue read — not only the briefed items. Pass `--no-read-all` to archive without marking anything read; the guard in `finish.py` skips `read-all` in every other mode or when the queue changed since input.

## Bundled files

The skill ships exactly these files and **nothing else is loaded or executed** — no other file, remote URL or generated code is part of the skill:

- `SKILL.md` — this file: modes, pipeline, slot budget, output format.
- `assets/config.example.yaml` — config template (defaults, `en` label bundle).
- `assets/interests.example.md` — reader profile template (`<…>` placeholders).
- `assets/feedback.example.md` — `+` / `-` / `~` feedback template.
- `references/setup.md` — install, config keys, scheduler wiring, `uk` label bundle.
- `scripts/prep.py` — reads the reader DB / builds `cache/input_<date>.json`, syncs feeds.
- `scripts/finish.py` — archives the digest, guarded `read-all`.
- `scripts/feeds.py` — adds missing feeds from config (`list`/`sync`/`selftest`).
- `scripts/news_sim_lib.py` — synthetic article set for the arithmetic self-check.
- `scripts/news_sim_check.py` — replays the slot-budget scenarios (read-only check).

## Permissions and side effects

User-authorised, scoped to the data directory the user's own init/install created:

- **Environment variables read**: `NEWS_DIGEST_HOME` (data directory) and `NEWS_DIGEST_INPUT` (optional input path for the simulation check); the scripts also resolve the reader binary on `PATH`. No other environment variable is read.
- **Files**: reads/writes only under `$NEWS_DIGEST_HOME` (`config.yaml`, `interests.md`, `feedback.md`, `cache/*`: `input_*.json`, `feeds_state.json`, `state.json`, `<date>.md`), plus the reader SQLite DB at `sources.bw_db` (read-only open; its path default `~/.blogwatcher-cli/blogwatcher-cli.db`). Nothing outside `$NEWS_DIGEST_HOME` is read or written.
- **Process**: invokes the configured feed-reader binary (`sources.bw_bin`, default `blogwatcher-cli`) as an argv list — no shell; the binary is validated as an existing executable file first.
- **Network**: only through the agent's own `web_search` / `web_extract` tools, and only for URLs the run needs. No script in this skill opens a network connection or imports an HTTP client.
- **Nothing else**: no other files, no remote code, no background daemon. Files in `$NEWS_DIGEST_HOME` are created only on the user's explicit request during init inside the user's own data directory; **nothing runs on a schedule unless the user creates the scheduler job themselves**. See `references/setup.md`.

Tool scope: `allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"` (frontmatter above).

Data directory: `$NEWS_DIGEST_HOME`, default `~/.hermes/news-digest` (the directory name predates the `news-brief` rename and is kept for compatibility). Nothing in this file may hardcode another location.

Skill directory: `$SKILL_DIR` below = the folder containing this `SKILL.md` (e.g. `~/.hermes/skills/news-brief`); every `scripts/…` and `assets/…` path is relative to it, so `cd "$SKILL_DIR"` before running any relative command.

## When to Use

- **Scheduled / manual brief** (`digest`): full brief from tracked feeds (`sources.adapter`).
- **Topic briefing** (`topic`): "what's new on X?" across feeds and/or web search.
- **Top-up / breaking window** (`flash`): same-day top-up or news from the last N hours.
- **Ad-hoc links / feeds** (`urls`): summarize and rank a list of URLs or RSS feeds without touching read state.
- **Install / tune / recover**: first run (no config yet → **Init**), change rules (`+` / `-` / `~` lines in `feedback.md`), update the scheduled job, or recover/merge past runs.

## Init (first run)

Run this check FIRST, before any mode: does `$NEWS_DIGEST_HOME/config.yaml` exist?

**No config → mode `init`.** `scripts/prep.py` enforces this too: without `$NEWS_DIGEST_HOME/config.yaml` it exits 2, reads no DB, runs no `scan`. In init:
1. Do NOT run selection, do NOT read feeds, do NOT touch `bw`.
2. Ask everything in **one block** (never question by question): language; how many items (`cap`, default 15); **which sections, in which order** (these become `sections` — rename the example's five to the user's language/topics); which topics matter; which to exclude; **who the reader is** (role, country, work format, which decisions they need — fills the reader-profile block in `interests.md`); **article source: `blogwatcher` (installed? path to its binary), or `none`** — a user without a reader must pick `none`, never be left on `blogwatcher`; direct RSS/Atom feed URLs are not a source adapter: they are read in `topic`/`urls` through the `rss-feeds` skill; where to deliver.
3. On the user's explicit request, write three files into the user's own `$NEWS_DIGEST_HOME` using `$SKILL_DIR/assets/config.example.yaml`, `$SKILL_DIR/assets/interests.example.md`, `$SKILL_DIR/assets/feedback.example.md` as templates filled from the answers: `config.yaml`, `interests.md`, `feedback.md`. Every placeholder in `interests.example.md` (`<…>`) must be replaced — no template persona ships. If the user already has an older profile file elsewhere, they can copy it into `$NEWS_DIGEST_HOME` as `interests.md` / `feedback.md` themselves (`references/setup.md §8`); the skill reads only `$NEWS_DIGEST_HOME` and never touches other directories.
4. Show a short summary of what was created and offer the first run: `python3 $SKILL_DIR/scripts/prep.py` (then the pipeline below).

These files are plain files in the user's data directory, written only when the user asks for init; no session memory or external state is touched. Re-init only on an explicit "re-initialise" request — never silently overwrite an existing config. Nothing is scheduled by the skill: a scheduler job exists only if the user creates it themselves (details, keys and optional scheduler wiring: `references/setup.md`).

## Config Resolution

Rules resolve in strict precedence (highest wins):
1. **Inline prompt overrides** — explicit topic, language, section list, or cap given by the user for this run.
2. **`$NEWS_DIGEST_HOME/feedback.md`** — standing `+` (boost) / `-` (drop) / `~` (soften) rules. A `-` line beats an active interest.
3. **`$NEWS_DIGEST_HOME/interests.md`** — active topics, priorities, exclusions.
4. **Ad-hoc fallback** — for a `topic`/`urls` request unrelated to the profile, group dynamically by sub-topic instead of forcing profile sections.

The three signs mean, exactly: `+` boost (may evict a weaker 🟡), `-` drop (beats even an active interest from `interests.md`), `~` soften (published only from leftover slots). Any other line in `feedback.md` is ignored — numbers never come from that file.

Numbers never come from `feedback.md` — they come from `config.yaml` only. Quota sub-keys, in full: `pattern` (non-empty list of case-insensitive substrings that make a candidate "quota-own"), `min_slots` (guaranteed slots, integer ≥ 0), `max_slots` (ceiling for that quota, integer ≥ 1, must be ≥ `min_slots`), `seen_key` (state key, niche only, default `seen_issue_ids`). A quota written as anything other than a map, a `pattern` that is a bare string, or `min_slots > max_slots` is rejected by `prep.py` with exit 2 — a silently dropped quota would remove the only protection those topics have.

| Key | Meaning | Default |
|---|---|---|
| `language` | digest language | `en` |
| `cap` | maximum items across ALL sections | 15 |
| `freshness_hours` | input older than this is stale | 12 |
| `security_ceiling` | hard ceiling on security clusters | 3 |
| `sections` | section names, in output order | see example |
| `quotas.<name>` | candidate-level quota: `pattern`, `min_slots`, `max_slots` | example |
| `quotas.arbiter` | who wins the last shared slot | `fx_over_security` |
| `sources.adapter` / `bw_bin` / `bw_db` | where articles come from: `blogwatcher` \| `none` | reads default to `blogwatcher`; **`scan` runs only when this key is written explicitly**; `bw_bin` empty = `blogwatcher-cli` from PATH; `bw_db` = `~/.blogwatcher-cli/blogwatcher-cli.db` |
| `delivery.target` | `local` \| `origin` \| `bot-chat` \| `telegram:<id>` | `local` |
| `labels.*` | every user-visible string (badges, `fact`, `so_what`, `source`, `unverified`, fixed section names, footer formula and the three concession lines) | the `en` set in the example |

`language` chooses the `labels` bundle (`en`/`uk` built in); it is read by the AGENT, not by the scripts — `prep.py`/`finish.py` never render text, so a non-English profile is that language only once `labels` is filled. `scan` (the one mutating step) runs only when `sources.adapter` is set **explicitly** in `config.yaml`; a defaults-only config stays read-only.

Missing key → default from `assets/config.example.yaml` (the examples are the single source of truth: an absent `sections`/`quotas` gets the example's values). Unknown key → warning, never an error. **Wrong type or out-of-range value → `prep.py` exits 2 and names the key** (e.g. `cap: 0`, `cap: "15"`, `security_ceiling > cap`, `sections: []`), because a silently accepted `cap: 0` publishes an empty brief and then marks the whole queue read. `sources.adapter` accepts only `blogwatcher` or `none`: direct RSS/Atom URLs are read by the `rss-feeds` skill in `topic`/`urls`, and `adapter: rss` is rejected with that explanation.

**Cap rule**: `cap` is a maximum over ALL sections combined (including `🧪` and `🔁`), not a target. Fewer relevant items → publish all. Only an inline prompt can override it for one run.

Paths: `$NEWS_DIGEST_HOME/config.yaml`, `interests.md`, `feedback.md`, `cache/input_YYYY-MM-DD.json`, `cache/YYYY-MM-DD.md`, `cache/state.json`. If `NEWS_DIGEST_HOME` is unset, use the default and say so once — never fail.

## Feeds (derived from interests)

Feeds are not configured by hand and never by the user: they are a *consequence* of the topic list. `config.yaml` holds `feeds.feeds` — a list of `{name, url, topic}` where `url` is the RSS/Atom URL itself — and `scripts/feeds.py` makes the reader match that list.

- **The user never runs the sync.** `prep.py` calls `feeds.py` itself before `scan` whenever the fingerprint of `interests.md` + `feeds.feeds` changed since the last sync (`cache/feeds_state.json`). Unchanged topics → silence; new topic → the missing feeds are added and picked up by the same `scan`. `feeds.auto_sync: false` disables this.
- **When the topic list changes, the agent does three things in one pass**: (1) add feeds for each NEW topic to `feeds.feeds`, one line per source with its `topic` tag; (2) check every new URL actually serves a feed by opening it with the agent's web tools (`web_extract` must show `<item>`/`<entry>` feed entries, not an HTML page) — a broken URL silently produces an empty source, worse than a missing one; (3) run `scripts/feeds.py sync --apply` and then `scripts/prep.py`.
- **Removal needs the user's word.** `feeds.py` only ever ADDS. To drop a feed, remove it from `feeds.feeds` and run `blogwatcher-cli remove "<name>" -y` explicitly — never as a side effect of a topic edit.
- **Prefer primary research over aggregators** when both exist: journal/publisher RSS, research-desk feeds, then general science press. Political news feeds stay as they are — this block is about topic coverage, not about replacing the base set.
- **Some hosts refuse non-browser clients** (HTTP 303 to a cookie notice, `cookies_not_supported`, 403 Cloudflare). Those feeds are useless in the reader: pick another source for the same topic instead of retrying. Known offenders are listed in `references/setup.md §12`.
- **`adapter: none` → no sync.** Without a reader there is nothing to add feeds to; `feeds.py` says so and exits 0.

## Modes

| Mode | Source adapter | Mutates read state? |
|---|---|---|
| `digest` | `scripts/prep.py` (writes `cache/input_<YYYY-MM-DD>.json`; the agent only reads that file) or `sources.bw_bin` `scan` + `articles`; **with `sources.adapter: none` there is no reader at all — the agent collects the articles itself (`web_search` / the `rss-feeds` skill / links the user gave); `prep.py` is optional in that case (running it just writes an empty `input_<date>.json`)** | Yes — ONLY after delivery |
| `topic` | `web_search` + the `rss-feeds` skill for direct feed URLs, or `articles` grep | No |
| `flash` | `articles` (same-day delta; a verb of the reader itself — the scripts never call it) or `rss-feeds --since YYYY-MM-DD` | Only if a full `digest` top-up |
| `urls` | `rss-feeds --json` for feeds; `web_extract` for pages | No |

Always invoke the feed reader through `sources.bw_bin`: an explicit path there wins; empty `bw_bin` means `blogwatcher-cli` resolved from `PATH`. Never invent another name (no `bw` wrapper) and never hardcode a path in this file.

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

## Slot Budget

Numbers below are read once from `config.yaml` (`cap`, `security_ceiling`, `quotas.*`); the rules themselves are fixed.

- `cap` alone is the budget: every section — profile sections and `🧪`/`🔁` alike — draws from the same slots. No section is guaranteed a slot, none is reserved, there is no section-level reserve arithmetic. The candidate-level quotas are the ONLY protection in this skill.
- `🧪` ≤ 1 and `🔁` ≤ 1 are maximums, never entitlements.
- **Fill order**: 🔴 → 🟡+ (`quotas.niche`, step 4 below) → 🟡 → `🧪`/`🔁` (one shared level; when only one can stay, keep the larger-impact one) → 🟢. A 🔴/🟡 candidate wins a slot over `🧪`/`🔁`; a 🟡+ item wins a slot over an ordinary 🟡. If no slot is left, skip the level (see eviction).
- **Candidate quotas** — they reserve no section slot; apply only when such candidates exist in today's input, never inflate:
  - `quotas.fx` (money / finance / rates / tariffs / salaries, matched by its `pattern`): ≤ `max_slots`; the best such candidate holds **≥ `min_slots`** whenever any such candidate exists — unless that candidate is itself 🔴 and is cut (cap guard or `security_ceiling`; see the guarantee below).
  - `quotas.security` (security / war / energy, matched by its `pattern`): **≤ `max_slots` = `security_ceiling` — a hard ceiling in every case, no condition attached**. These two numbers are one setting written twice: **`security_ceiling` is authoritative**, and a config where `max_slots ≠ security_ceiling` is rejected by `prep.py` (exit 2), never silently resolved. These clusters enter from the deterministic ranked order; merge same-event items (shelling waves, blackouts) into one cluster first, do not pad. They have no dedicated section — publish them in whichever configured section fits (policy/world).
  - **Guarantee — identical for both quotas**: each keeps **≥ `min_slots` against non-🔴 eviction** — a quota candidate evicts any other NON-QUOTA non-🔴 element if that is what it takes: ordinary 🟡/🟢/`🧪`/`🔁` or the 🟡+ item (same set as eviction steps (1)–(4)). **Between the two quotas the arbiter decides, and only the arbiter**: `quotas.arbiter` = `fx_over_security` means FX wins the contested slot and the security quota yields — a security candidate never evicts an FX candidate, and rank order never decides this. Both can be present at once whenever two slots are free: the guarantee is not exclusive, the arbiter only breaks the tie for the LAST slot. Against a 🔴 a quota guarantees nothing: if its own candidate is 🔴 it sits in the 🔴 set and can be cut there.
  - **The concession list is complete — a quota is conceded in exactly three cases**, exactly ONE of which reaches the footer (see Output Format): (i) the last free non-🔴 slot goes to FX **while a security candidate was still eligible under the ceiling** — no security candidate competing means no concession, so no line → `labels.footer.fx_took_last_slot`; (ii) no other non-🔴 element is left to evict, i.e. every remaining slot is 🔴 → `labels.footer.cap_all_red`; (iii) the quota's own cluster is 🔴 and is dropped as a 🔴 — by the cap guard (`#🔴 > cap`) or by the security ceiling → `labels.footer.quota_cluster_cut` with `reason` substituted from the run's own label set: `cap-guard` when the guard dropped it, `labels.footer.ceiling_reason` (the ceiling phrase, e.g. `≤{security_ceiling}`) when the ceiling did — **if both cuts hit quota clusters of different quotas, the guard wins the label**, because the guard runs first and the ceiling only ever sees its survivors. **If the quota's own 🔴 cluster was published (it survived both cuts), nothing was conceded — print no line at all**, even when `#🔴 = cap` exactly; `cap_all_red` is for the run where every remaining slot is 🔴 **and** a quota candidate was actually displaced by one. **Precedence when several hold: (iii) > (i) > (ii)** — the highest-precedence case is the one printed, and the other concessions of that run are not printed as extra lines. A quota item never evicts a 🔴.
- **Eviction order when over budget** — the mirror of the fill order, defined here ONCE (no other line restates it): (1) weakest 🟢 trend items, (2) `🧪`/`🔁` (shared level), (3) weakest ordinary 🟡 (duplicates of an already-covered topic first), (4) the 🟡+ item. Step (3) fires as soon as (1)–(2) are exhausted — it is not limited to duplicate cases. Quota items are exempt from (1)–(4): each keeps ≥ `min_slots` whenever a candidate exists, and yields only when no other non-🔴 element is left to evict (every remaining slot 🔴), or when their own cluster is 🔴 and is cut by case (a) or (b) below. A quota item never evicts a 🔴, and a 🔴 is never cut for 🟡/🟢/`🧪`/`🔁`/🟡+.
- **A 🔴 is cut in exactly TWO cases, in this fixed ORDER**: first (a) the **cap guard**, when `#🔴 > cap` — it trims the 🔴 set to `cap` by dropping the lowest-ranked clusters; then (b) the **security ceiling**, applied to the survivors of (a), which drops surplus 🔴 security clusters even when `#🔴 ≤ cap` and the set would otherwise stay whole. The order matters and is not interchangeable: running the ceiling first would drop a different set and leave a different number of freed slots. There is no third case.
- **Cap guard for 🔴** (`#🔴 > cap`): trim the 🔴 set down to `cap` by dropping the LOWEST clusters in the step-2 tie-break order — (a) least impact on money / work / safety, (b) stalest, (c) fewest independent sources — until `#🔴 = cap`. The security ceiling applies to 🔴 too: a 🔴 security cluster counts against it like any other, so surplus 🔴 security clusters are dropped even when `#🔴 ≤ cap`. The 🔴 set stays whole only when `#🔴 ≤ cap` **and** the ceiling removes no 🔴 security cluster; otherwise only non-🔴 levels are evicted on top of those two cuts.
- **Refill after 🔴 cuts**: the cap guard and the ceiling can together leave `#🔴 < cap`. **A cluster cut by either is out for this run: it can never be pulled back by the refill.** Freed slots are filled up to `cap` from candidates that were NOT cut — first the remaining `cap + 2` pool members not yet published, then, once that pool is exhausted, the following clusters of the step-2 deterministic ranked order, any tier included. **The security ceiling binds the refill too**: a security candidate is never pulled in when the brief already holds `security_ceiling` security clusters — the refill skips past it to the next eligible item (🟡+/🟡/`🧪`/`🔁`/🟢, and a 🔴 only if some 🔴 survived uncut outside "top"). The refill item is verified before publishing, one at a time — the ONE exception to the `cap + 2` verify bound. Pick in the step-2 level order with the tie-break inside a tier. A slot stays empty only when no free candidates are left at all; then publish fewer than `cap`, never invent or pad an item.
- **`quotas.niche` (🟡+, optional)**: conditional, never guaranteed a slot. When it fires it takes **exactly `max_slots` = 1 slot — 1 issue → 1 item** (one `- ` bullet holding 1–2 key facts), never 2 items, never 2 slots. `min_slots` here is `0` or `1` and states the guarantee: `0` = no guarantee (fills only a leftover slot), `1` = it wins a slot over an ordinary 🟡 like the other quotas. Its level is above ordinary 🟡 and above all `🧪`/`🔁`/`🟢`, below any 🔴, so that specialist topics are not washed out by geopolitics. It is inert only when the input has no new issue (the issue id is already in `state.json` under `quotas.niche.seen_key`, default `seen_issue_ids`); then write `labels.no_items` rather than inventing one or padding from unrelated articles. Eviction position: step (4).

## Output Format

- **Language and UI strings**: `language` selects the label bundle; every user-visible string (section headings, badge words, `labels.fact`, `labels.so_what`, `labels.source`, `labels.unverified`, footer formula labels and the three concession lines) comes from `labels.*` in `config.yaml`, never from a literal in this skill. `language` and `labels` are consumed by the AGENT, not by the scripts — `prep.py`/`finish.py` only echo them and never render text. Built-in bundles: `en` and `uk` (see `assets/config.example.yaml` for the `en` set and `references/setup.md` for the `uk` set); any other language → write the strings yourself into `labels`.
- **Sections**: the `sections` list from `config.yaml`, in its order; omit empty sections. The FIRST configured section carries the empty-streak rule: before concluding `labels.no_items`, explicitly check EVERY candidate touching money, obligations, permits and deadlines; only then write the section off and bump `laws_empty_streak` (see Finalizing) — 3 empty runs in a row → add a line to the proposals section.
- **Fixed extra sections** (from leftover slots; omit in `topic`/`urls` unless asked) — names from `labels.sections`:
  - `labels.sections.out_of_profile` — max 1 major signal outside the profile.
  - `labels.sections.recheck` — max 1 high-impact item from an excluded topic. This is the ONE sanctioned exception to the "drop exclusions" rule: publishing an excluded topic here is deliberate and must be visible as such, never smuggled into a normal section. The ONE dedup check reads `seen_topics` from `state.json`: a topic inside the last-5 window is not republished (see Finalizing).
  - `labels.sections.proposals` — conditional, one rule only: appears if a clear signal drift is detected **OR** `laws_empty_streak` ≥ 3. No other trigger.
- **Item layout** (scannable — badge + bold lead, tight metadata, clear consequence):
  ```markdown
  - 🔴 **<lead>** — **<labels.fact>** 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences of concrete consequences (for the reader, companies, the country).
  ```
  If the body is unconfirmed (fallback ladder item (2)) — same layout with `labels.unverified` right after the badge and no categorical `labels.fact`:
  ```markdown
  - 🔴 **<lead>** <labels.unverified> — per the source: 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences, with the same hedge.
  ```
- **Footer**: attrition stats with units spelled out for every number; never mix articles and clusters:
  `labels.footer.formula` — `picked X of K clusters (of Y articles; relevant clusters Z; dropped Z−X)`
  where `Y` = input articles, `K` = clusters after dedup (incl. cross-language), `Z` = clusters surviving exclusion filtering PLUS the out-of-profile / re-check clusters published as `🧪`/`🔁` (each counted once, so `Z` never excludes a published item), `X` = items published. Check before delivering: `dropped = Z − X` and `X ≤ Z ≤ K ≤ Y`. Only the labels translate; the symbols never change. **In `topic`/`urls` modes there is no input cache and no cluster pool, so there are no `Y`/`K`/`Z` to report: omit the footer entirely** — publish `N` items in their sections and never invent attrition numbers.
- **Concession line**: if a quota conceded, add ONE separate line right after the formula — one of the three `labels.footer.*` messages from the Slot Budget, with `security_ceiling` substituted. The cut-cluster line stays mandatory even when the refill later filled the freed slot: the concession happened at the cut and is not undone by the refill. **Precedence (iii) > (i) > (ii)**, exactly one line, never two; never fold it into the formula, never omit it when it happened.


## Finalizing

**Precondition — run FIRST, before any delivery or archive command**: check `generated_at` in `$NEWS_DIGEST_HOME/cache/input_YYYY-MM-DD.json` — the single freshness criterion. If `generated_at` is older than `freshness_hours`, stop and ask for confirmation before publishing, archiving or marking anything read. `generated_at` is UTC and the threshold is an interval, so a timezone offset alone never makes the input stale: subtract `generated_at` from the current UTC time, never compare strings with local time. **`finish.py` enforces this itself** and exits **3** (archive not written, `read-all` not run, message on stderr) so a cron wrapper can tell a lost brief from a normal run; the freshness check does not apply when there is no input at all (`topic`/`urls`, or `adapter: none` with no `prep.py`) — then the archive is written normally. With `adapter: none` there is no read state, but `state.json` is still written after delivery (`seen_topics`, `laws_empty_streak`; `seen_issue_ids` stays `[]`), because the `🔁` dedup window and the first-section counter do not depend on a reader.

**Delivery target** — never guessed: in an interactive session it is the assistant's reply in the current channel; on a schedule it is `delivery.target` (`local` = stored only; `origin` / `bot-chat` / `telegram:<id>` = pushed). Never push into another job's chat; the feed reader has no `send` verb — do not invent one.

**Order is fixed: deliver → archive + read-all → state.**

Then — only if the run is not stale and the unread count still matches the input — archive and mark articles read in one step:
```bash
# the brief lives in the session scratch dir at an explicit path (not $TMPDIR, not /tmp)
python3 $SKILL_DIR/scripts/finish.py --file <session scratch>/news_digest.md
# archive only, skip marking read: --no-read-all
python3 $SKILL_DIR/scripts/finish.py --file <session scratch>/news_digest.md --no-read-all
```
**Scope guard before `read-all`** — it marks EVERY unread article read, not only the briefed ones. Compare the live unread count against the input's `unread_count` first (db path = `sources.bw_db`):
```bash
sqlite3 -readonly "$(python3 $SKILL_DIR/scripts/prep.py --print-config | python3 -c 'import json,sys;print(json.load(sys.stdin)["sources"]["bw_db"])')" \
  "SELECT COUNT(*) FROM articles WHERE is_read=0;"
```
If they differ, articles arrived after the input was built and `read-all` would silently swallow them — archive with `--no-read-all` and let the next run pick them up. **`finish.py` enforces this itself**: it skips `read-all` (archive still written, exit 0, one reason line on stderr) when the adapter is not `blogwatcher`, when `cache/input_<date>.json` is missing or has no `unread_count`, when the brief has no `- ` items, when the input carries no article URLs or the brief cites none of the input's article URLs (so an unrelated brief cannot clear the queue), or when the live unread count differs from `input.unread_count`. The manual check below is for deciding BEFORE delivery; the script does not take your word for it. Never mark read before delivery: if the run fails mid-way, unread items would be lost. Skip `read-all` in `topic` and `urls` modes. With `sources.adapter: none` there is no read state to mutate, so a `digest` run there also skips `read-all` and **omits the footer** (the footer counts clusters from a reader input; with none there is no Y to report).

**Path mismatch pitfall**: in a setup where the reader writes `input_<date>.json` to `~/.hermes/cache/news-digest/` while `finish.py` looks under `$NEWS_DIGEST_HOME/cache/`, finish silently skips `read-all` (archive still written). Fix: `cp ~/.hermes/cache/news-digest/input_<date>.json ~/.hermes/news-digest/cache/` after the live-unread check, then re-run `finish.py`.

In the same step (after delivery + read-all, never before) write the cross-run state the `🔁`, niche-quota and first-section rules read — `$NEWS_DIGEST_HOME/cache/state.json`, created if missing:
```json
{
  "seen_topics": ["<topic keys of the last 5 🔁 items, newest first>"],
  "seen_issue_ids": ["<niche-quota issue id/date already covered>"],
  "laws_empty_streak": 0
}
```
`seen_topics` is the ONE dedup rule for `🔁`: a topic inside the window (last 5) is not republished — no second "not twice in a row" rule, no `last_recheck_topic` field; keep the window at 5 so an old topic can come back. `seen_issue_ids` stops the niche quota from re-publishing a covered issue (the older key `seen_js_issues` is read as `seen_issue_ids` when the new key is absent). `laws_empty_streak` counts consecutive runs with the FIRST configured section empty: +1 when empty, reset to 0 when something is published; at 3 → a line in the proposals section. The name comes from the original profile — it means "the first section", not "laws", so a renamed first section uses the same counter.

## Tuning

- **Feedback (`+` / `-` / `~`)**: update `$NEWS_DIGEST_HOME/feedback.md` (it overrides `interests.md`). Numbers are not read from it — `cap` and ceilings live in `config.yaml`.
- **Numbers / language / sections**: edit `$NEWS_DIGEST_HOME/config.yaml`, never this file.
- **Scheduler**: the job's prompt REPLACES wholesale on update — always pass the complete prompt text, and omit fields you do not mean to change. Keep durable rules in BOTH the job prompt and `feedback.md`, then verify by reading the job definition back.
- **Recover past runs**: an injected "previous run's output" may be truncated. Read the full delivery from the scheduler's output directory (`<timestamp>.md`, the response section; failed runs end with an error section).
- **Same-day repeat runs**: the reader only shows articles arriving after the last `read-all`. Present as a top-up, or merge with the earlier `<timestamp>.md` when a combined view is requested.

## Self-check

`python3 scripts/news_sim_check.py` replays three canonical scenarios (A: cap−1 with 13 🔴 + FX; B: `cap` with cap+2 🔴 and more than `security_ceiling` security clusters; C: an FX 🔴 cut by the cap guard) against the slot rules and asserts: no cut cluster is republished, the ceiling binds the refill, exactly one footer concession line fires. Exit 0 = the wording still matches the arithmetic; non-zero = a rule was broken — fix before shipping. Synthetic tiers on purpose: it checks the arithmetic, not the step-2 ranking heuristic. `--cap N` and `--ceiling N` retarget the run (defaults 15/3); the default parameters also assert the exact canonical numbers. The same input is then replayed under several `cap`/`ceiling` pairs — if X or the concession line never moves, the check exits 1, which is what catches numbers quietly drifting back into the code. Run it after ANY edit to the Slot Budget, the footer format — or to `cap`/`security_ceiling`.

`python3 scripts/feeds.py selftest` validates the feeds logic without network or a reader DB (exit 0 = config-list parsing and add/remove diffing still hold). Run it after ANY edit to `scripts/feeds.py`, `scripts/prep.py` (the auto-sync trigger), or the `feeds` block shape. A live sync check is `feeds.py sync` (dry, prints the plan) and `feeds.py list` (config vs reader); run both before shipping a new topic so a broken `feeds.feeds` entry never reaches a scan.
