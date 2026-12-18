---
name: news-brief
description: 'Use for news briefs: read, filter, tune; marks cited items read.'
version: 3.7.2
author: Hermes
license: MIT
allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [News, Digest, Cron, RSS, Filtering, Research]
    related_skills: [blogwatcher, rss-feeds]
    permissions:
      env: [NEWS_DIGEST_HOME, NEWS_DIGEST_INPUT, PATH]
      read:
        - '$NEWS_DIGEST_HOME/**'
        - '$NEWS_DIGEST_HOME/config.yaml'
        - '$NEWS_DIGEST_HOME/interests.md'
        - '$NEWS_DIGEST_HOME/feedback.md'
        - '$NEWS_DIGEST_HOME/cache/**'
        - '~/.blogwatcher-cli/blogwatcher-cli.db'
      write:
        - '$NEWS_DIGEST_HOME/**'
        # default sources.bw_db — reader SQLite DB, written through the reader binary (add / scan / read <id>)
        - '~/.blogwatcher-cli/blogwatcher-cli.db'
        # self-check --report only (tempfile.gettempdir())
        - '$TMPDIR/**'
      exec: ['blogwatcher-cli']
---

# News Brief

Read, cluster, verify, and format a news brief from tracked feeds, direct RSS/Atom URLs, web search, or user-supplied links. **No personal data lives in this skill**: the profile, the rules, the numbers and the paths come from the user's data directory, resolved below.

**Disclosure — per-article read state**: after a `digest` is delivered, `scripts/finish.py` archives it and (by default) marks ONLY the input articles actually cited in the brief as read — one reader `read <id>` call per article id, checked against the input's ids and still unread on one DB handle; newer articles that arrived after `prep.py` are never touched. No bulk `read-all` is ever issued. Pass `--no-read-all` to archive without marking anything read; the guard in `finish.py` skips marking in every other mode or when the brief cites none of the input's article ids.

## Bundled files

The skill ships exactly these files and **nothing else is loaded or executed** — no other file, remote URL or generated code is part of the skill:

- this file — modes, init, finalizing, self-check, pointers to the normative references.
- `references/setup.md` — install, config keys, scheduler wiring, `uk` label bundle.
- `references/config.md` — normative config precedence, keys and validation rules.
- `references/feeds.md` — normative feeds-from-topics rules.
- `references/pipeline.md` — normative Pipeline rules (clustering, ranking, verification, fallback).
- `references/slot-budget.md` — normative Slot Budget rules (fill, quotas, cuts, refill).
- `references/output-format.md` — normative Output Format rules (layout, footer, concession line).
- `assets/config.example.yaml` — config template (defaults, `en` label bundle).
- `assets/interests.example.md` — reader profile template (`<…>` placeholders).
- `assets/feedback.example.md` — `+` / `-` / `~` feedback template.
- `scripts/prep.py` — CLI orchestrator: config → feeds sync → scan → reads the reader DB → `cache/input_<date>.json`.
- `scripts/prep_config.py` — config loading, defaults and merge rules for `prep.py`.
- `scripts/prep_validate.py` — config type/range validation for `prep.py`.
- `scripts/prep_input.py` — read-only reader DB query and input JSON assembly for `prep.py`.
- `scripts/finish.py` — archives the digest, marks the brief's articles read by input id.
- `scripts/feeds.py` — adds missing feeds from config (`list`/`sync`/`selftest`).
- `scripts/reader_env.py` — reads `NEWS_DIGEST_HOME` / `NEWS_DIGEST_INPUT` for the scripts.
- `scripts/news_sim_lib.py` — synthetic article set for the arithmetic self-check.
- `scripts/news_sim_check.py` — replays the slot-budget scenarios (read-only check).

## Permissions and side effects

User-authorised; every path, environment variable and executable below is declared under `metadata.hermes.permissions` above:

- **Environment variables read**: `NEWS_DIGEST_HOME` (data directory), `NEWS_DIGEST_INPUT` (optional input path for the simulation check) and `PATH` (reader binary lookup); declared under `metadata.hermes.permissions` above. No other environment variable is read.
- **Files**: the skill keeps its configuration (`config.yaml`, `interests.md`, `feedback.md`) and its per-run bookkeeping (seen topics, counters, the day's input and the archived digest) in `$NEWS_DIGEST_HOME` and `$NEWS_DIGEST_HOME/cache/` — all declared under `metadata.hermes.permissions` above (file table: `references/setup.md §3`). **Reader SQLite DB**: the scripts open the DB at `sources.bw_db` (default `~/.blogwatcher-cli/blogwatcher-cli.db`) read-only (`mode=ro`) for counts, article reads and the per-article unread check, and the skill **writes** to that same DB through the reader binary — `feeds.py sync --apply` adds missing feeds (`add`), `prep.py` runs `scan` (unless `--no-scan` or `adapter: none`), and `finish.py` marks cited input articles read with one `read <id>` per article id (single-article and idempotent; no bulk `read-all`). That DB path (with its SQLite sidecar files) is the only file written outside `$NEWS_DIGEST_HOME` besides the self-check report, and is declared in `metadata.hermes.permissions.write` (as well as `read`). If `sources.bw_db` points anywhere else, the user approves that path explicitly. **Temp dir**: the optional self-check `--report PATH` writes one new markdown file only inside the system temp directory (`tempfile.gettempdir()`, declared as `$TMPDIR/**` in `metadata.hermes.permissions.write`); the file is created exclusively and existing files and symlinks are refused. Nothing else outside `$NEWS_DIGEST_HOME` is read or written.
- **Process**: invokes the configured feed-reader binary (`sources.bw_bin`, default `blogwatcher-cli`) as an argv list — no shell; the binary is validated as an existing executable file first.
- **Network**: only through the agent's own `web_search` / `web_extract` tools, and only for URLs the run needs. No script in this skill opens a network connection or imports an HTTP client.
- **Nothing else**: no other files, no remote code, no background daemon. Files in `$NEWS_DIGEST_HOME` are created only on the user's explicit request during init inside the user's own data directory; **nothing runs on a schedule unless the user creates the scheduler job themselves**. See `references/setup.md`.

Tool scope: `allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"` (frontmatter above).

Data directory: `$NEWS_DIGEST_HOME`, default `~/.hermes/news-digest` (the directory name predates the `news-brief` rename and is kept for compatibility). Nothing in this file may hardcode another location.

Skill directory: `$SKILL_DIR` = the folder containing this file (e.g. `~/.hermes/skills/news-brief`); every relative path below is relative to it, so `cd "$SKILL_DIR"` before running any relative command.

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
3. On the user's explicit request, write three files into the user's own `$NEWS_DIGEST_HOME` using `$SKILL_DIR/assets/config.example.yaml`, `$SKILL_DIR/assets/interests.example.md`, `$SKILL_DIR/assets/feedback.example.md` as templates filled from the answers: `config.yaml`, `interests.md`, `feedback.md`. Every placeholder in `interests.example.md` (`<…>`) must be replaced — no template persona ships. If the user already has an older profile file elsewhere, they can copy it into `$NEWS_DIGEST_HOME` as `interests.md` / `feedback.md` themselves (`references/setup.md §8`); the skill reads profile files only from `$NEWS_DIGEST_HOME` and never copies from other directories.
4. Show a short summary of what was created and offer the first run: `python3 $SKILL_DIR/scripts/prep.py` (then the pipeline below).

These files are plain files in the user's data directory, written only when the user asks for init; no session memory or external state is touched. Re-init only on an explicit "re-initialise" request — never silently overwrite an existing config. Nothing is scheduled by the skill: a scheduler job exists only if the user creates it themselves (details, keys and optional scheduler wiring: `references/setup.md`).

## Config Resolution

Normative rules: `references/config.md` (precedence, keys, validation); full key table: `references/setup.md §5`. Summary: inline prompt overrides → `feedback.md` (`+` boost / `-` drop / `~` soften) → `interests.md` → ad-hoc grouping in `topic`/`urls`. A `-` line beats an active interest; numbers come only from `config.yaml`, never from `feedback.md`. Missing key → default from `assets/config.example.yaml`; unknown key → warning; wrong type/out-of-range → `prep.py` exits 2 and names the key (`cap` int ≥ 1, `security_ceiling` ≤ `cap`, `sources.adapter` `blogwatcher`|`none`, `quotas.security.max_slots == security_ceiling`). `prep.py` requires PyYAML when `config.yaml` exists (missing → exit 2, fail-closed). `scan` runs only when `sources.adapter` is written explicitly. **`cap` is a maximum over ALL sections, not a target.** All files live under `$NEWS_DIGEST_HOME`; if `NEWS_DIGEST_HOME` is unset use the default and say so once.

## Feeds (derived from interests)

Normative rules: `references/feeds.md`. Summary: feeds are a consequence of topics (`feeds.feeds` = `{name, url, topic}` list); `prep.py` calls `feeds.py` itself before `scan` when the fingerprint of `interests.md` + `feeds.feeds` changed (`cache/feeds_state.json`; `feeds.auto_sync: false` disables). On a topic change the agent adds feeds, verifies each URL serves a real feed (`web_extract` shows `<item>`/`<entry>` entries), then runs `scripts/feeds.py sync --apply` and `scripts/prep.py`. `feeds.py` only ADDS — removal is explicit and needs the user's word. Prefer primary sources; known non-browser-refusing hosts: `references/setup.md §12`. `adapter: none` → no sync.

## Modes

| Mode | Source adapter | Mutates read state? |
|---|---|---|
| `digest` | `scripts/prep.py` (writes `cache/input_<YYYY-MM-DD>.json`; the agent only reads that file) or `sources.bw_bin` `scan` + `articles`; **with `sources.adapter: none` there is no reader at all — the agent collects the articles itself (`web_search` / the `rss-feeds` skill / links the user gave); `prep.py` is optional in that case (running it just writes an empty `input_<date>.json`)** | Yes — ONLY after delivery |
| `topic` | `web_search` + the `rss-feeds` skill for direct feed URLs, or `articles` grep | No |
| `flash` | `articles` (same-day delta; a verb of the reader itself — the scripts never call it) or `rss-feeds --since YYYY-MM-DD` | Only if a full `digest` top-up |
| `urls` | `rss-feeds --json` for feeds; `web_extract` for pages | No |

Always invoke the feed reader through `sources.bw_bin`: an explicit path there wins; empty `bw_bin` means `blogwatcher-cli` resolved from `PATH`. Never invent another name (no `bw` wrapper) and never hardcode a path in this file.

## Pipeline

Normative rules: `references/pipeline.md` (read before running a mode). Summary, in order:

1. **Collect** every candidate from the chosen adapter — never pre-truncate `articles` before scoring.
2. **Cluster & triage**: cluster by EVENT (entity + number/date + verb; cross-language headlines merge); one canonical URL per cluster (primary source > quality outlet > aggregator); one cluster per event trajectory; drop exclusions, clickbait and weak items (an active interest beats exclusions, a `-` feedback rule beats both); rank by impact: 🔴 High (direct impact on this user), 🟡 Medium (systemic shift), 🟢 Trend, 🟣 Signal / Re-check, plus optional 🟡+ (`quotas.niche` only); tie-break: money/work/safety impact → freshness → independent sources. "Top" = first `cap` clusters of this order; **verification candidates** = `cap + 2`.
3. **Verify finalists** with `web_extract` ONLY on the `cap + 2` verification candidates (sole exception: a step-4 refill item, one at a time when its slot is filled). Headline must match body — else rewrite or drop. Fallback ladder, boilerplate extraction (incl. Ukrainian news CMS pages) and `labels.unverified` hedging are specified in `references/pipeline.md`. Never fetch a URL with raw HTTP from Bash or scripts.
4. **Trim to cap**: apply the Slot Budget below, then cut to `cap` (unless an inline override).

## Slot Budget

Normative rules: `references/slot-budget.md` — read it before trimming; it is unchanged and binding. Summary:

- `cap` is the only budget: every section (profile and `🧪`/`🔁`) draws from the same slots; no section is guaranteed one; candidate quotas are the only protection.
- **Fill order** 🔴 → 🟡+ → 🟡 → `🧪`/`🔁` → 🟢; **eviction order** is the mirror (🟢 → `🧪`/`🔁` → ordinary 🟡 → 🟡+); a quota candidate evicts any non-🔴 non-quota element to keep **≥ `min_slots`** whenever such a candidate exists; between `fx` and `security` the `quotas.arbiter` decides (`fx_over_security` = FX wins the contested slot). Never evict or cut a 🔴 for a lower tier; a quota item never evicts a 🔴.
- **Quotas**: `quotas.fx` and `quotas.security` ≤ `max_slots`; `security_ceiling` is authoritative and a hard ceiling in every case (a `max_slots ≠ security_ceiling` config is rejected with exit 2). `quotas.niche` (🟡+) is optional, conditional, `max_slots` = 1 slot (1 issue → 1 item), inert when its issue id is already in `state.json` (`seen_key`).
- **🔴 cuts, fixed order**: first the **cap guard** (`#🔴 > cap` → drop lowest-ranked 🔴 down to `cap`), then the **security ceiling** on the survivors. **Cut clusters never return**; freed slots refill from the remaining `cap + 2` pool, then the ranked list, in fill order — the ceiling binds the refill; a slot stays empty only when no candidates remain.
- **Concession lines** (exactly one, precedence (iii) > (i) > (ii)): (i) FX took the last non-🔴 slot while a security candidate was still eligible → `labels.footer.fx_took_last_slot`; (ii) cap is all 🔴 → `labels.footer.cap_all_red`; (iii) a quota's own 🔴 cluster was cut → `labels.footer.quota_cluster_cut` (`reason`: `cap-guard` or the ceiling phrase). If the quota's own 🔴 cluster was published, no concession line is printed.

## Output Format

Normative rules: `references/output-format.md` — read it before writing the brief; item layout and footer wording are defined there. Summary:

- **Language / labels**: every user-visible string comes from `labels.*` in `config.yaml` (built-in `en` and `uk` bundles; any other language → write `labels` yourself); the agent renders text, the scripts never do.
- **Sections**: `sections` from config, in order; omit empty ones; the FIRST section carries the empty-streak rule (`laws_empty_streak` ≥ 3 → proposals line). Fixed extra sections from leftover slots (omit in `topic`/`urls` unless asked): `🧪 out_of_profile` (max 1), `🔁 recheck` (max 1, dedup window `seen_topics` last 5), `📌 proposals` (only on signal drift OR `laws_empty_streak` ≥ 3).
- **Item layout**: `- 🔴 **<lead>** — **<labels.fact>** …` + `  ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)` + `  **<labels.so_what>** …`; unconfirmed items put `labels.unverified` after the badge and hedge the fact. See `references/output-format.md` for the exact templates.
- **Footer**: `labels.footer.formula` — `picked X of K clusters (of Y articles; relevant clusters Z; dropped Z−X)` with `X ≤ Z ≤ K ≤ Y`; never mix articles and clusters; in `topic`/`urls` omit the footer entirely. Add at most ONE concession line right after the formula, chosen by the Slot Budget precedence.

## Finalizing

**Precondition — run FIRST, before any delivery or archive command**: check `generated_at` in `$NEWS_DIGEST_HOME/cache/input_YYYY-MM-DD.json` — the single freshness criterion. If `generated_at` is older than `freshness_hours`, stop and ask for confirmation before publishing, archiving or marking anything read. `generated_at` is UTC and the threshold is an interval, so a timezone offset alone never makes the input stale: subtract `generated_at` from the current UTC time, never compare strings with local time. **`finish.py` enforces this itself** and exits **3** (archive not written, nothing marked read, message on stderr) so a cron wrapper can tell a lost brief from a normal run; the freshness check does not apply when there is no input at all (`topic`/`urls`, or `adapter: none` with no `prep.py`) — then the archive is written normally. With `adapter: none` there is no read state, but `state.json` is still written after delivery (`seen_topics`, `laws_empty_streak`; `seen_issue_ids` stays `[]`), because the `🔁` dedup window and the first-section counter do not depend on a reader.

**Delivery target** — never guessed: in an interactive session it is the assistant's reply in the current channel; on a schedule it is `delivery.target` (`local` = stored only; `origin` / `bot-chat` / `telegram:<id>` = pushed). Never push into another job's chat; the feed reader has no `send` verb — do not invent one.

**Order is fixed: deliver → archive + mark briefed articles read → state.**

Then — only if the run is not stale — archive and mark the briefed articles read in one step:
```bash
# the brief lives in the session scratch dir at an explicit path (not $TMPDIR, not /tmp)
python3 $SKILL_DIR/scripts/finish.py --file <session scratch>/news_digest.md
# archive only, mark nothing read: --no-read-all
python3 $SKILL_DIR/scripts/finish.py --file <session scratch>/news_digest.md --no-read-all
```
**Per-article marking (no bulk `read-all`)** — `finish.py` never marks the whole queue. It takes the article ids from `cache/input_<date>.json` whose URLs are cited in the brief, re-checks on one DB handle that those ids are still unread (`SELECT id FROM articles WHERE is_read=0 AND id IN (...)`), and calls `blogwatcher-cli --db DB read <id>` only for that intersection; newly arrived articles are never touched. It skips marking (archive still written, exit 0, one `read skipped: <reason>` line on stderr) when the adapter is not `blogwatcher`, `cache/input_<date>.json` is missing, the brief has no `- ` items, the input carries no article URLs or the brief cites none of them, the input has articles without an integer `id` (older input format), or the unread set cannot be read. A failed `read` does not stop the remaining ids; the summary line `read: N marked, M skipped (already read or gone), K failed` goes to stdout and the exit code is 1 only if any `read` call failed. Never mark read before delivery: if the run fails mid-way, unread items would be lost. Skip marking in `topic` and `urls` modes. With `sources.adapter: none` there is no read state to mutate, so a `digest` run there also skips marking and **omits the footer** (the footer counts clusters from a reader input; with none there is no Y to report).

In the same step (after delivery + marking read, never before) write the cross-run state the `🔁`, niche-quota and first-section rules read — `$NEWS_DIGEST_HOME/cache/state.json`, created if missing:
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
- **Same-day repeat runs**: the reader only shows articles arriving after the last brief's articles were marked read. Present as a top-up, or merge with the earlier `<timestamp>.md` when a combined view is requested.

## Self-check

`python3 scripts/news_sim_check.py` replays three canonical scenarios (A: cap−1 with 13 🔴 + FX; B: `cap` with cap+2 🔴 and more than `security_ceiling` security clusters; C: an FX 🔴 cut by the cap guard) against the slot rules and asserts: no cut cluster is republished, the ceiling binds the refill, exactly one footer concession line fires. Exit 0 = the wording still matches the arithmetic; non-zero = a rule was broken — fix before shipping. Synthetic tiers on purpose: it checks the arithmetic, not the step-2 ranking heuristic. `--cap N` and `--ceiling N` retarget the run (defaults 15/3); the default parameters also assert the exact canonical numbers. The same input is then replayed under several `cap`/`ceiling` pairs — if X or the concession line never moves, the check exits 1, which is what catches numbers quietly drifting back into the code. Run it after ANY edit to the Slot Budget, the footer format — or to `cap`/`security_ceiling`. `--report PATH` writes a markdown report into the system temp directory (`tempfile.gettempdir()`, declared as `$TMPDIR/**` in `metadata.hermes.permissions.write`); the path must be inside the temp directory only — cwd and other paths exit 2, symlinks and existing files are refused, and the file is created exclusively (never overwritten). It is the only file the skill writes outside `$NEWS_DIGEST_HOME` other than the reader DB (`sources.bw_db`), matching the declaration above.

`python3 scripts/feeds.py selftest` validates the feeds logic without network or a reader DB (exit 0 = config-list parsing and add/remove diffing still hold). Run it after ANY edit to `scripts/feeds.py`, `scripts/prep.py` / `scripts/prep_config.py` / `scripts/prep_validate.py` / `scripts/prep_input.py` (the auto-sync trigger and config/input rules), or the `feeds` block shape. A live sync check is `feeds.py sync` (dry, prints the plan) and `feeds.py list` (config vs reader); run both before shipping a new topic so a broken `feeds.feeds` entry never reaches a scan.
