---
name: news-brief
description: 'News briefs: read, filter, tune; user feeds; mark cited read'
version: 3.9.7
author: Hermes
license: MIT
allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [News, Digest, Cron, RSS, Filtering, Research]
    related_skills: [blogwatcher, rss-feeds]
    permissions:
      env: [NEWS_DIGEST_HOME, PATH, HOME, PYTHONPATH, PYTHONDONTWRITEBYTECODE, TMPDIR, TEMP, TMP]
      read:
        - '$NEWS_DIGEST_HOME/**'
        - '$NEWS_DIGEST_HOME/config.yaml'
        - '$NEWS_DIGEST_HOME/interests.md'
        - '$NEWS_DIGEST_HOME/feedback.md'
        - '$NEWS_DIGEST_HOME/cache/**'
        - '$TMPDIR/**'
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

**Disclosure — per-article read state**: after a `digest` is delivered, `scripts/finish.py` archives it and (by default) marks ONLY the input articles actually cited in the brief as read — one reader `read <id>` call per article id, checked against the input's ids and still unread on one DB handle; newer articles that arrived after `prep.py` are never touched. No bulk `read-all` is ever issued. Pass `--no-read-all` to archive without marking anything read; the guard in `finish.py` skips marking in every other mode or when the brief cites none of the input's article ids. Citation matching is exact: only a full normalized-URL match to a Markdown link destination or bare URL token outside code counts; URL prefixes, other query strings/fragments and code snippets never mark an article.

**Disclosure — add-only feed subscriptions**: feeds enter the reader only from `feeds.feeds` in the user's `config.yaml` — a list the user supplied and confirmed verbatim (https URLs only). With `sources.adapter: blogwatcher` written explicitly and a non-empty `feeds.feeds`, `scripts/feeds.py` adds exactly those entries to the reader DB through `blogwatcher-cli add` (`prep.py` runs the pass when the fingerprint of `interests.md` + `feeds.feeds` changed; `feeds.py sync --apply` runs only on explicit user request). The agent never chooses, discovers or auto-subscribes a feed; it never removes one. `feeds.auto_sync: false` or `--no-scan` disables the automatic pass.

## Bundled files

The skill ships exactly these files and **nothing else is loaded or executed** — no other file, remote URL or generated code is part of the skill:

- this file — workflow, init, finalizing, self-check, pointers to the normative references.
- `references/setup.md` — install (compose.yaml with a pinned tag+digest only), prerequisites, data dir, init, post-install check.
- `references/setup-config.md` — `§5` config keys, types, defaults, label bundles.
- `references/setup-ops.md` — `§6–§7` scripts, exit codes, scheduler wiring.
- `references/setup-details.md` — `§10, §12` troubleshooting, feeds commands.
- `references/setup-gotchas.md` — `§11` freshness, read-state, encoding, `--file` path rules.
- `references/config.md` — config precedence and validation summary (owner: `scripts/news_config.py`).
- `references/feeds.md` — user-supplied feed rules (owner: `scripts/feeds.py`).
- `references/pipeline.md` — Pipeline judgment: clustering, ranking, verification, fallback.
- `references/slot-budget.md` — Slot Budget contract: input/output, quotas, cuts, refill, concession.
- `references/output-format.md` — Output Format: sections, item templates, footer, state.json.
- `assets/config.example.yaml` — config template = authoritative defaults (`uk` label bundle).
- `assets/interests.example.md`, `assets/feedback.example.md` — profile templates (replace all `<…>` / demo rules).
- `assets/slots-input.schema.json`, `assets/slots-output.schema.json` — `slots.py` I/O schemas.
- `scripts/digest.py` — single CLI entry: `prep|select|finish`, `ORDER`, `LIFECYCLE`, `EXIT_CODES`.
- `scripts/prep.py`, `prep_input.py`, `prep_warn.py`, `prep_scan.py` — prep CLI, DB/input, warnings, scan/sync.
- `scripts/finish.py`, `finish_life.py`, `finish_mark.py` — finish CLI, freshness/date, exact-URL per-id marking.
- `scripts/slots.py`, `slots_core.py`, `slots_select.py`, `slots_quota.py`, `slots_result.py` — selection and footer arithmetic.
- `scripts/news_config.py`, `news_defaults.py`, `news_validate.py`, `news_validate_quotas.py`, `news_validate_feed.py`, `news_util.py` — one config owner.
- `scripts/feeds.py`, `feeds_core.py` — reader feed sync (`list`/`sync`/`fingerprint`/`selftest`), add-only.
- `scripts/reader_env.py`, `reader_bin.py` — the only env reader (explicit allowlist); validated executable resolver.
- `scripts/news_sim_check.py`, `news_selfcase.py` — compact runnable self-check (slots scenarios, config, finish per-id citation, feeds).

## Permissions and side effects

User-authorised; every path, environment variable and executable below is declared under `metadata.hermes.permissions` above:

- **Environment variables read**: only the declared allowlist `NEWS_DIGEST_HOME` (data directory), `PATH` (reader binary lookup via `shutil.which`), `HOME`, `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, `TMPDIR`, `TEMP`, `TMP` (Python's `tempfile.gettempdir()`); all reads live in `scripts/reader_env.py` and the child-process helper builds its environment from that same allowlist — no helper enumerates or copies the full process environment. No other environment variable is read.
- **Feed subscriptions (add-only write)**: only for feeds the user supplied and confirmed verbatim in the current request and listed in `config.yaml` under `feeds.feeds`, when `sources.adapter: blogwatcher` is written explicitly, `scripts/feeds.py` adds them to the reader DB through `blogwatcher-cli --db DB add <name> <url> --feed-url <url>` (`sync --apply` only on explicit user request, or the automatic `prep.py` pass when the fingerprint of `interests.md` + `feeds.feeds` changed and `feeds.auto_sync` is true and `--no-scan` is absent). URLs are validated to be `https://` only; the agent never chooses, discovers, guesses or subscribes any feed the user did not supply, and the reader never changes read state from this path. `feeds.auto_sync: false` turns the automatic pass off.
- **Files**: the skill keeps its configuration (`config.yaml`, `interests.md`, `feedback.md`) and its per-run bookkeeping (seen topics, counters, the day's input and the archived digest) in `$NEWS_DIGEST_HOME` and `$NEWS_DIGEST_HOME/cache/` — all declared under `metadata.hermes.permissions` above (file table: `references/setup.md §3`). **Reader SQLite DB**: the scripts open the DB at `sources.bw_db` (default `~/.blogwatcher-cli/blogwatcher-cli.db`) read-only (`mode=ro`) for counts, article reads and the per-article unread check, and the skill **writes** to that same DB through the reader binary — `feeds.py sync --apply` adds missing feeds (`add`), `prep.py` runs `scan` (unless `--no-scan` or `adapter: none`), and `finish.py` marks cited input articles read with one `read <id>` per article id (single-article and idempotent; no bulk `read-all`; an article is eligible only on an exact normalized-URL citation, never a prefix/substring or code text). That DB path (with its SQLite sidecar files) is the only file written outside `$NEWS_DIGEST_HOME` besides the self-check report, and is declared in `metadata.hermes.permissions.write` (as well as `read`). If `sources.bw_db` points anywhere else, the user approves that path explicitly. **Input and Temp dir**: `finish.py --file PATH` reads only a regular non-symlink file inside `$NEWS_DIGEST_HOME` or `tempfile.gettempdir()` (symlinks and outside paths → exit 2, nothing archived); the optional self-check `--report PATH` writes one new markdown file only inside the system temp directory (`tempfile.gettempdir()`, declared as `$TMPDIR/**` in `metadata.hermes.permissions.write`); the file is created exclusively and existing files and symlinks are refused. Apart from the reader DB and the declared temp-dir file, nothing else outside `$NEWS_DIGEST_HOME` is read or written.
- **Process**: invokes the configured feed-reader binary (`sources.bw_bin`, default `blogwatcher-cli`) as an argv list — no shell; the binary is validated as an existing executable file first. `feeds_core.py`, `finish_mark.py` and `prep_scan.py` are the only callers (`add`, `read <id>`, `scan`).
- **Network**: only through the agent's own `web_search` / `web_extract` tools, and only for URLs the run needs. No script in this skill opens a network connection or imports an HTTP client.
- **Nothing else**: no other files, no remote code, no background daemon. Files in `$NEWS_DIGEST_HOME` are written only when the user explicitly asks for setup, inside the user's own data directory, and an existing file is never overwritten; **nothing runs on a schedule unless the user creates the scheduler job themselves**. See `references/setup.md`.

Tool scope: `allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"` (frontmatter above).

Data directory: `$NEWS_DIGEST_HOME`, default `~/.hermes/news-digest` (the directory name predates the `news-brief` rename and is kept for compatibility). Nothing in this file may hardcode another location.

Skill directory: `$SKILL_DIR` = the folder containing this file (e.g. `~/.hermes/skills/news-brief`); every relative path below is relative to it, so `cd "$SKILL_DIR"` before running any relative command.

## When to Use

- **Scheduled / manual brief** (`digest`): full brief from tracked feeds (`sources.adapter`).
- **Topic briefing** (`topic`): "what's new on X?" across feeds and/or web search.
- **Ad-hoc links / feeds** (`urls`): summarize and rank a list of URLs or RSS feeds without touching read state.
- **Install / tune / recover**: first run (no config yet → **Init**), change rules (`+` / `-` / `~` lines in `feedback.md`), update the scheduled job, or recover/merge past runs.

## Init (first run)

Run this check FIRST, before any mode: does `$NEWS_DIGEST_HOME/config.yaml` exist?

**No config → mode `init`.** `scripts/prep.py` enforces this too: without `$NEWS_DIGEST_HOME/config.yaml` it exits 2, reads no DB, runs no `scan`. In init:
1. Do NOT run selection, do NOT read feeds, do NOT touch `bw`.
2. Ask everything in **one block** (never question by question): language; how many items (`cap`, default 15); **which sections, in which order** (`sections`); which topics matter; which to exclude; **who the reader is** (fills the reader-profile block in `interests.md`); **article source: `blogwatcher` (installed? path to its binary), or `none`** — a user without a reader must pick `none`; direct RSS/Atom feed URLs are not a source adapter (read in `topic`/`urls` through `rss-feeds`); `delivery.target`; label bundle (`uk` example, `en` in `references/setup-config.md §5`, or write `labels`); optional `quotas.niche` (pattern / 0-1 min_slots / `seen_key`). `quotas.arbiter` accepts only `fx_over_security`; a broken quota node is rejected with exit 2 (it would silently drop protection).
3. Only if the user explicitly asks to save the setup, write plain setup data — `config.yaml`, `interests.md`, `feedback.md` — into the user's own `$NEWS_DIGEST_HOME`, filled from the user's answers (templates `assets/*.example.*`; replace every placeholder and demo rule). Create each as a new file only (exclusive create); never overwrite an existing file: if any of the three already exists, skip it, say so and ask before touching it. If `language` ≠ `uk`, fill the full matching `labels` block.
4. Show a short summary and offer the first run: `python3 $SKILL_DIR/scripts/prep.py`.

These are one-time setup data files in the user's own data directory, written only on an explicit request, never overwritten, and nothing is read from other directories. Re-init only on an explicit "re-initialise" request. Nothing is scheduled by the skill (scheduler wiring: `references/setup-ops.md §7`).

## Config Resolution

Owner: `scripts/news_config.py` (defaults = `assets/config.example.yaml`, one validator for every script); details: `references/config.md`, `references/setup-config.md §5`. Inline prompt overrides → `feedback.md` (`+` boost / `-` drop / `~` soften) → `interests.md` → ad-hoc grouping in `topic`/`urls`. Numbers come only from `config.yaml`. Missing key → example default; unknown key → warning; wrong type/range → exit 2 naming the key. `prep.py`/`finish.py`/`feeds.py`/`slots.py` require PyYAML to read `config.yaml` (missing → exit 2 naming `yaml` + interpreter, never silent defaults). `scan`, auto-sync and `read <id>` run only when `sources.adapter` is written explicitly. **`cap` is a maximum over ALL sections, not a target.**

## Feeds (user-supplied only)

Normative rules + commands: `references/feeds.md`, `references/setup-details.md §12`. Feeds come only from URLs the user supplied and confirmed verbatim in the current request, written into `feeds.feeds` (https only). The agent may propose candidate names and URLs but must not add or subscribe anything until the user confirms those exact URLs; it never discovers or auto-selects a feed. `prep.py` calls `feeds.py` before `scan` when the fingerprint of `interests.md` + `feeds.feeds` changed (`cache/feeds_state.json`); `feeds.py` only ADDS entries already in that list (removal is explicit). `adapter: none` → no sync.

## Modes

| Mode | Source | Mutates read state? |
|---|---|---|
| `digest` | `scripts/prep.py` → `cache/input_<YYYY-MM-DD>.json` with `articles` (+`id`) | Yes — only cited input ids, after delivery |
| `topic` | `web_search` + `rss-feeds` skill, or `articles` | No |
| `urls` | `feeds`/`web_extract` for supplied links | No |

`finish.py --mode` accepts only `digest|topic|urls` (no `flash` mode; same-day top-up = repeat `digest` or `topic`). Always invoke the reader through `sources.bw_bin` (validated executable; empty = `blogwatcher-cli` from `PATH`).

## Pipeline

Normative rules: `references/pipeline.md`. Summary: (1) collect all candidates; (2) cluster by EVENT, drop exclusions, rank by impact tier then tie-break; "top" = first `cap` clusters of this ranked order, verification candidates = first `cap + 2`; (3) verify with `web_extract` ONLY those `cap + 2` (exception: every item placed by the Slot Budget — refill or quota candidate — verified one per slot it actually takes), fallback ladder and `labels.unverified` per `pipeline.md`; never fetch URLs with raw HTTP from Bash; (4) trim with `scripts/slots.py` — never hand-apply slot rules.

## Selection contract (owner: `scripts/slots.py`)

Input/output shapes: `assets/slots-input.schema.json`, `assets/slots-output.schema.json`; full policy and concession precedence: `references/slot-budget.md`.

```json
{"candidates": [{"id": "c1", "tier": "red|niche|yellow|signal|green",
   "title": "<canonical title>", "tags": "<canonical categories>",
   "section": "<configured section>", "quota": ["fx"]}],
 "counts": {"articles": 128, "clusters": 20, "relevant": 15}}
```

- Candidate order is YOUR ranked order; the script never ranks, clusters or fetches. `niche` = 🟡+ (only non-🔴); `quota` explicit list overrides pattern membership; pattern matching = case-insensitive substring in trimmed `title + tags`.
- 🟡+/niche and security items go to the section matching their topic; if none fits, to the FIRST configured section. For `tier: "signal"` put the `labels.sections.out_of_profile` / `labels.sections.recheck` heading in `section`; these render after the configured sections.
- `counts`: `Y` articles, `K` clusters after dedup, `Z` clusters surviving exclusion filtering PLUS every out-of-profile/re-check candidate supplied in `candidates` (counted whether or not it is published). Omitted cascade `K = len(candidates)`, `Y = K`, `Z = K`; ints ≥ 0; `X ≤ Z ≤ K ≤ Y` else exit 2.
- Output: `published`, `reds`, `picks`, `cut`, `evicted`, `concession`, `concession_line`, `footer {X,K,Y,Z,Z_minus_X,formula}`, `counts {security,fx,niche}`. `published` is final (≤ `cap`); `footer` and `concession_line` are the only footer numbers/wording.
- `niche` `min_slots` holds against ordinary non-🔴 eviction and yields to a core quota only after every ordinary non-quota victim is gone (quota-vs-quota, no footer line). `quotas.arbiter: fx_over_security` decides FX vs security for the last contested slot only. Exactly one 🔴 cut order: cap guard → security ceiling → FX ceiling; cuts never return; refill honours all ceilings. No section is guaranteed a slot.
- `config`: `--config config.yaml` or embedded `config`; neither → `$NEWS_DIGEST_HOME/config.yaml` if present, else example defaults. Bad input/config/placeholders → exit 2, no traceback.

## Output Format

Templates, sections and state schema: `references/output-format.md`. Every user-visible string comes from `labels.*` (`language` selects the bundle; `uk` = `assets/config.example.yaml`, `en` = `references/setup-config.md §5`, any other → write `labels` yourself). `slots.py` renders `footer.formula` and `concession_line`; the agent renders the rest. Sections follow `sections` order, omit empty ones; `labels.no_items` only for the FIRST configured section (after checking every money/obligation candidate); fixed extra sections `🧪`/`🔁`/`📌` per `output-format.md`.

## Finalizing

Freshness, midnight rollover, `--mode` behavior, encoding, `--file` path rules and archive naming are enforced by `finish.py` and documented in `references/setup-gotchas.md §11` and `references/setup-ops.md §6`; the state file schema is in `references/output-format.md`.

- **Freshness**: `generated_at` (UTC) in `cache/input_<date>.json` older than `freshness_hours` → `finish.py` exits **3** (no archive, nothing marked read, reason on stderr). No input at all (`topic`/`urls`, no `input_<date>.json`) or `adapter: none` → check does not apply.
- **Order is fixed: prep → select → DELIVER → archive + mark cited input articles read → state.** Never mark read before delivery.
- **Per-article marking (no bulk `read-all`)**: `finish.py` takes article `id`s from `cache/input_<date>.json` whose `url` is exactly cited in the archived brief (full normalized-URL match to a Markdown link destination or a bare URL token outside code; a prefix, other query/fragment or code snippet never cites it), re-checks them unread (`COALESCE(is_read,0)=0`) on one DB handle, and calls `bw --db DB read <id>` once per id. It skips marking (archive still written, exit 0, reason on stderr) when `sources.adapter` is not explicitly `blogwatcher`, input is missing/broken, an article lacks an integer `id`, the brief has no `- ` items, or the brief cites none of the input URLs. A failed `read` does not stop the rest; exit 1 only if any `read` failed. `--mode topic|urls` never marks; `--no-read-all` archives only. Uncited and orphan articles stay unread. `--file` must be a regular non-symlink file inside the data dir or `tempfile.gettempdir()`.
- **Delivery target** — never guessed: interactive = reply in the current channel; scheduled = `delivery.target` (`local`/`origin`/`bot-chat`/`telegram:<id>`); the reader has no `send` verb.
- **State**: after delivery + marking, write `$NEWS_DIGEST_HOME/cache/state.json` (`seen_topics`, `seen_issue_ids`, `laws_empty_streak`; rules in `references/output-format.md`). `adapter: none`: skip marking, omit footer, still write state.

```bash
python3 $SKILL_DIR/scripts/digest.py prep   [--no-scan] [--date YYYY-MM-DD]
python3 $SKILL_DIR/scripts/digest.py select --input <scratch>/candidates.json --config "$NEWS_DIGEST_HOME/config.yaml"
python3 $SKILL_DIR/scripts/digest.py finish --file <session scratch>/news_digest.md
python3 $SKILL_DIR/scripts/digest.py finish --file <session scratch>/news_digest.md --no-read-all
python3 $SKILL_DIR/scripts/digest.py finish --file <session scratch>/news_digest.md --mode topic --no-read-all
```

An existing same-day archive is never overwritten → `cache/<date>-<HHMMSS>.md` (with `-1`, `-2`, … if taken). `prep.py`, `slots.py`, `finish.py` remain direct entry points; `digest.py` forwards and owns exit codes.

## Tuning

- **Feedback (`+` / `-` / `~`)**: edit `$NEWS_DIGEST_HOME/feedback.md`; numbers never come from it.
- **Numbers / language / sections**: edit `$NEWS_DIGEST_HOME/config.yaml`, never this file.
- **Scheduler**: job prompt updates REPLACE wholesale — pass the complete prompt; verify by reading the job back. Keep durable rules in BOTH the job prompt and `feedback.md`.
- **Same-day repeat / top-up**: present as a top-up (repeat `digest`, or `topic` for last N hours). Use the per-article read state; never bulk-reset.

## Self-check

- `python3 scripts/news_sim_check.py` — compact runnable contract self-check: slot scenarios with cap/ceiling invariants and niche/pattern quotas, config validation (defaults = example, bad values), per-id finish marking including exact-URL citation regressions (prefix/query/fragment/code/embedded URL, near-collision ids), archive `--file` path restrictions and archive symlink/exclusive-create checks, feed scheme validation and `feeds.py selftest`. Exit 0 = selected behaviour, citation matching, config and feeds agree; non-zero = a rule was broken. `--cap N`/`--ceiling N` retarget; `--light` is accepted for compatibility (no long fuzz pass in the published suite); `--report PATH` writes one new markdown file only inside `tempfile.gettempdir()` (existing files/symlinks/outside paths → exit 2, exclusive create).
- `python3 scripts/feeds.py selftest` — feed parsing/normalization/add-apply without network or DB (exit 0 = ok).
- The full 5000-run fuzz/differential and mutation-testing suites live outside the published skill in the repo's `dev/` directory (`dev/run_contract.py`, `dev/harnesses/`); they are not bundled or executed by the skill.
