# Installing and configuring news-brief

The skill contains no personal data. Everything that makes it "yours" is the `$NEWS_DIGEST_HOME`
directory with three files: `config.yaml`, `interests.md`, `feedback.md`.

All commands below run from the skill directory. Once, first:

```bash
SKILL_DIR="$HOME/.hermes/skills/news-brief"   # the directory holding SKILL.md
cd "$SKILL_DIR"
```

---

## 1. Prerequisites

| Thing | Why | Required |
|---|---|---|
| Python ≥ 3.9 | `scripts/prep.py`, `scripts/finish.py`, the check | yes |
| `sqlite3` (CLI) | manual DB inspection (optional — `finish.py` uses Python's `sqlite3`) | no |
| PyYAML | reads `config.yaml` (`python3 -m pip install pyyaml`) | yes — if `config.yaml` exists and PyYAML is missing, `prep.py` exits 2 (fail-closed, defaults are not applied) |
| `blogwatcher-cli` | article source (`sources.adapter: blogwatcher`) | no — `none` works (the agent then collects the articles itself; direct RSS/Atom feeds — the `rss-feeds` skill, modes `topic`/`urls`) |

Check:

```bash
python3 -V && python3 -c "import yaml" 2>/dev/null || echo "PyYAML missing — config.yaml cannot be read"
command -v sqlite3
```

## 2. blogwatcher-cli (feeds)

Either way:

```bash
# Go
go install github.com/JulienTant/blogwatcher-cli/cmd/blogwatcher-cli@latest

# binary (macOS Apple Silicon; for others — the same URL with linux/darwin + arm64/amd64)
curl -sL https://github.com/JulienTant/blogwatcher-cli/releases/latest/download/blogwatcher-cli_darwin_arm64.tar.gz \
  | tar xz -C ~/.local/bin blogwatcher-cli
```

Docker (compose only; pinned tag + digest — never the mutable `latest`). Save as `compose.yaml`:

```yaml
services:
  blogwatcher:
    image: ghcr.io/julientant/blogwatcher-cli:0.2.1@sha256:e7a5d0cb2dcb94602ea89623236331219755bc4ff97ea4d3a9a7ae8a2ca7d36e
    volumes: ["blogwatcher-cli:/data"]
    environment: {BLOGWATCHER_DB: /data/blogwatcher-cli.db}
    command: ["scan"]
volumes:
  blogwatcher-cli:
```

```bash
docker compose up -d
```

Pin a specific tag and digest for the image; never run the floating `latest` tag — verify with
`docker buildx imagetools inspect ghcr.io/julientant/blogwatcher-cli:<tag>`.

Next, fill the feeds and point the config at the paths:

```bash
blogwatcher-cli add "Hacker News" "https://news.ycombinator.com/rss"   # or without a URL — auto-discovery
blogwatcher-cli import feeds.opml                                       # in bulk, from OPML
blogwatcher-cli blogs                                                   # verify
```

Default DB: `~/.blogwatcher-cli/blogwatcher-cli.db` (overridden by `--db` or `BLOGWATCHER_DB`).
In the config that is `sources.bw_db`; the skill finds the binary itself — `blogwatcher-cli` in `PATH`.
Leave `sources.bw_bin` empty (`""`) unless the reader is not in `PATH` — then write the full path
as an override. The skill needs no `bw`.

Verify that the skill sees the reader:

```bash
command -v blogwatcher-cli
```

## 3. Data directory

```bash
export NEWS_DIGEST_HOME="$HOME/.hermes/news-digest"   # default, may be left unset
mkdir -p "$NEWS_DIGEST_HOME/cache"
```

| File | Created by | Purpose |
|---|---|---|
| `config.yaml` | init (or you) | numbers, language, sections, source, delivery |
| `interests.md` | init (or you) | profile: active topics, priorities, exclusions |
| `feedback.md` | init (or you) | `+` / `-` / `~` rules |
| `cache/input_<date>.json` | `scripts/prep.py` | run input (articles + rules + config) |
| `cache/<date>.md` | `scripts/finish.py` | archive of the delivered digest |
| `cache/state.json` | the agent after delivery | `seen_topics`, `seen_issue_ids`, `laws_empty_streak` |

`NEWS_DIGEST_HOME` unset → `~/.hermes/news-digest`, no error. The scripts read the variable themselves;
the `--home DIR` flag overrides it for one call.

## 4. Initialisation

The skill starts by checking `$NEWS_DIGEST_HOME/config.yaml`. No file → mode **init**:
the skill does not read feeds; it asks everything in one block and creates three files from `assets/*.example.*`:

- the digest language;
- how many items (`cap`, default 15);
- **section names and order** (they go into `sections`; the five names in the example are a template — rename them to suit yourself);
- the topics you care about, and what to exclude;
- **who reads it**: role, country, work format, which decisions they need (fills "Who reads it" in `interests.md`);
- **article source**: `blogwatcher` (whether it is installed, the path to the binary) or `none`.
  No reader → `none`; leaving `blogwatcher` without a reader installed is not allowed — the first run fails.
  Direct RSS/Atom feeds are **not** an `adapter`: the `rss-feeds` skill reads them in `topic`/`urls` modes,
  and the schema has no key for a feed list (so `adapter: rss` is rejected with an explanation);
- where to deliver.

**Already have profile files elsewhere?** The skill reads profile files only from `$NEWS_DIGEST_HOME` (the reader DB is separate — §8). If your
`interests.md` / `feedback.md` live in another directory, copy them into `$NEWS_DIGEST_HOME` yourself
(§8) instead of copying the templates.

The same thing by hand (from the skill directory, `$SKILL_DIR` from §1):

```bash
export NEWS_DIGEST_HOME="$HOME/.hermes/news-digest"
mkdir -p "$NEWS_DIGEST_HOME/cache"
cp "$SKILL_DIR/assets/config.example.yaml"   "$NEWS_DIGEST_HOME/config.yaml"
cp "$SKILL_DIR/assets/interests.example.md"  "$NEWS_DIGEST_HOME/interests.md"
cp "$SKILL_DIR/assets/feedback.example.md"   "$NEWS_DIGEST_HOME/feedback.md"
$EDITOR "$NEWS_DIGEST_HOME/config.yaml"
```

The example is a template: replace the `<…>` placeholders in `interests.md` with your own answers
(no author persona ships there).

Verify that the config reads the way the skill will read it:

```bash
python3 scripts/prep.py --print-config
```

First run (creates the input, marks nothing as read):

```bash
python3 scripts/prep.py
# news-prep: scan: exit 0 · ...
# news-prep: unread 128 of 12 feeds
# news-prep: → ~/.hermes/news-digest/cache/input_YYYY-MM-DD.json
```

Without `config.yaml`, `prep.py` does not work: exit 2, "init needed", no DB read, no `scan`.
Exception for tests — explicit `--force-defaults`.

## 5. config.yaml — every key in full

| Key | Type | Default | What it does / what it affects |
|---|---|---|---|
| `version` | int | `1` | schema version; change it only together with the skill |
| `language` | str | `en` | digest language: section headings, badges, footer |
| `cap` | int ≥ 1 | `15` | maximum items across ALL sections combined; a ceiling, not a target. `0`, a negative, a fractional value or a string → exit 2: such a cap yields an empty digest |
| `freshness_hours` | int | `12` | input older than this (by `generated_at`, UTC) is not archived and nothing is marked read, writes no `state.json` |
| `security_ceiling` | int ≥ 0, ≤ `cap` | `3` | hard ceiling on security clusters; cuts both 🔴 and refill; must equal `quotas.security.max_slots`. Greater than `cap` → exit 2 (a ceiling cannot exceed the budget) |
| `sections` | list[str] | the 5 sections in the example | section names and order; the FIRST section gets the `laws_empty_streak` rule |
| `sources.adapter` | str | `blogwatcher` | `blogwatcher` — `prep.py` scans and reads the DB; `none` — the agent collects articles by hand. Other values → exit 2; direct RSS/Atom feeds are read by the `rss-feeds` skill in `topic`/`urls` modes (the schema has no key for a feed list, so `adapter: rss` is rejected with an explanation) |
| `sources.bw_bin` | path | `""` | empty → `blogwatcher-cli` from `PATH`; an explicit path is an override (optional); `~` is expanded |
| `sources.bw_db` | path | `~/.blogwatcher-cli/blogwatcher-cli.db` | the reader's SQLite DB; used for `scan` data and the per-article unread check |
| `quotas.<name>.pattern` | list[str] | — | substrings (case-insensitive) that make a candidate "quota-own" |
| `quotas.<name>.min_slots` | int | — | guarantee: that many slots the candidate takes among non-🔴 items, if the candidate exists |
| `quotas.<name>.max_slots` | int | — | ceiling for this quota in the final digest |
| `quotas.arbiter` | str | `fx_over_security` | who takes the last shared slot; no other value is supported |
| `quotas.niche` | map | none | OPTIONAL third quota, the sole owner of the 🟡+ tier; without it the tier does not appear |
| `quotas.niche.seen_key` | str | `seen_issue_ids` | key in `state.json` so the same issue is not published twice; must match the key the agent writes to `state.json` (the older `seen_js_issues` is read as an alias) |
| `delivery.target` | str | `local` | `local` — save only; `origin` / `bot-chat` / `telegram:<id>` — push |
| `labels.*` | map | the `en` set | every visible string: `fact`, `so_what`, `source`, `unverified`, `no_items`, `sections.{out_of_profile,recheck,proposals}`, `footer.{formula,cap_all_red,fx_took_last_slot,quota_cluster_cut}`. Read by the AGENT; the scripts only echo them and render nothing |

**`language` is not a dead key, but neither is it a translator.** It selects the `labels` bundle: `uk` and `en`
are built in (both ship here — the `en` set is the default, the `uk` pack is the section below); for any other
language write the strings yourself into `labels`. The scripts (`prep.py`, `finish.py`) do not use `language`/`labels`: they generate no digest text, so an English profile
gets the language you asked for only once `labels` holds the matching strings — copy the `en` or
`uk` bundle below (never hand the agent an empty `labels` map). This is the most common first-setup mistake.

```yaml
# English bundle (the default in assets/config.example.yaml)
language: en
labels:
  no_items: "none"
  fact: "Fact:"
  so_what: "So what?"
  source: "Source"
  unverified: "⚠️ unverified"
  sections:
    out_of_profile: "🧪 Out of profile"
    recheck: "🔁 Re-check"
    proposals: "📌 Profile suggestions"
  footer:
    formula: "picked {X} of {K} clusters (of {Y} articles; relevant clusters {Z}; dropped {Z_minus_X})"
    cap_all_red: "FX/security quota conceded: cap is all 🔴"
    fx_took_last_slot: "security quota conceded: FX took the last slot"
    quota_cluster_cut: "FX/security quota conceded: quota 🔴 cluster was cut ({reason})"
    ceiling_reason: "security ceiling ≤{security_ceiling}"
```

### Ukrainian label bundle (`language: uk`)

Optional language pack for a Ukrainian digest. Copy this block into `config.yaml` instead of the English
one above — the keys and structure are identical to `assets/config.example.yaml`:

```yaml
language: uk
labels:
  no_items: "немає"
  fact: "Факт:"
  so_what: "І що тепер?"
  source: "Джерело"
  unverified: "⚠️ не верифіковано"
  sections:
    out_of_profile: "🧪 Поза профілем"
    recheck: "🔁 Ре-перевірка"
    proposals: "📌 Пропозиції по профілю"
  footer:
    formula: "відібрано {X} з {K} кластерів (зі {Y} статей; релевантних кластерів {Z}; відсіяно {Z_minus_X})"
    cap_all_red: "квота FX/безпеки поступилася: cap повністю 🔴"
    fx_took_last_slot: "квота безпеки поступилася: останній слот пішов FX"
    quota_cluster_cut: "квота FX/безпеки поступилася: 🔴-кластер квоти вирізано ({reason})"
    ceiling_reason: "стеля безпеки ≤{security_ceiling}"
```

Reading rules: missing key → default from `assets/config.example.yaml` (that file is the single source of
defaults, `sections` and `quotas` included); unknown key → warning on stderr and ignored; `~` is expanded;
`sources`/`delivery` nesting is one level deep.

**A wrong type or value is an error, not a warning.** `prep.py` validates `cap` (integer ≥ 1),
`security_ceiling` (integer ≥ 0 and ≤ `cap`), `freshness_hours` (number > 0), `language` (a non-empty string),
`sections` (a non-empty list of strings), `sources.adapter` (`blogwatcher` | `none`), `quotas.arbiter`
(only `fx_over_security` — any other value would mean quietly working against the config) and
`quotas.security.max_slots` (must equal `security_ceiling`: it is one limit, and two different
numbers make the behaviour undefined), and for every
violated key it writes the line `prep: invalid config — <key>: …`
and exits with code **2**, reading neither the DB nor `scan`. The reason: `cap: 0` used to be accepted silently and the digest came out empty and was archived. A config check without
such an error does not exist: `--print-config` also fails with code 2 when the config is invalid.

Example settings:

```yaml
# shorter digest, fresher input
cap: 10
freshness_hours: 6

# no reader — the agent fetches RSS/links itself
sources:
  adapter: none

# a specialised 🟡+ tier quota (e.g. releases of one project)
quotas:
  niche:
    pattern: ["release", "launch"]
    min_slots: 0
    max_slots: 1
    seen_key: seen_issue_ids
```

## 6. Scripts

Every call runs from the skill directory (`cd "$SKILL_DIR"`, §1); relative `scripts/…` paths do not work outside it.

`scripts/prep.py` imports the shipped helper modules `scripts/prep_config.py` (load/merge),
`scripts/prep_validate.py` (validation), `scripts/prep_input.py` (reader DB + input JSON)
and `scripts/reader_env.py` (environment reads) — keep all five together in the skill
directory; the CLI flags below are unchanged.

```bash
python3 scripts/prep.py --help
python3 scripts/prep.py                 # scan + unread → cache/input_<date>.json
python3 scripts/prep.py --no-scan       # no network request (only what is already in the DB)
python3 scripts/prep.py --print-config  # resolved config (JSON), then exit
python3 scripts/prep.py --force-defaults # no config.yaml, defaults only — tests only

python3 scripts/finish.py --help
python3 scripts/finish.py --file digest.md                 # archive + mark briefed articles read (by id)
python3 scripts/finish.py --file digest.md --no-read-all   # archive only; mark nothing read
cat digest.md | python3 scripts/finish.py --stdin
python3 scripts/finish.py --print-config                   # home · archive_dir · adapter · bw_bin

python3 scripts/news_sim_check.py                        # slot-budget arithmetic, changes no state
python3 scripts/news_sim_check.py --cap 5 --ceiling 1    # the same scenarios with other parameters
python3 scripts/news_sim_check.py --report "$TMPDIR/sim.md"  # markdown report; temp dir only, never overwrites, else exit 2
```

Exit codes of `prep.py`: `0` — ok; `1` — DB/input not read; `2` — bad directory/usage,
no `config.yaml` (init needed) or **invalid config** (a `prep: invalid config — <key>: …` line
per broken key). In every exit-2 case the state is unchanged.
`finish.py`: `0` — archive written, and either per-article marking ran or it was **deliberately skipped**
(`read skipped: <reason>` on stderr); `1` — no `bw` or a `read` command failed (the archive is already
there; remaining ids were still attempted); `2` — no input, empty text, directory unavailable (no archive);
`3` — the input is stale (older than `freshness_hours`: no archive, nothing marked read).

Per-article marking in `finish.py` (no bulk `read-all` is ever issued): it takes the article ids from
`cache/input_<date>.json` whose URLs are cited in the archive, re-checks **on one DB handle** that those
ids are still unread (`SELECT id FROM articles WHERE is_read=0 AND id IN (...)`), and calls
`blogwatcher-cli --db DB read <id>` only for that intersection. Newly arrived articles are never touched.
It skips marking (archive written, exit 0, reason on stderr) when the adapter is not `blogwatcher`, when
`cache/input_<date>.json` is missing, when the archive contains no `- ` item, when the input has no article
URLs or the archive cites none of those URLs, when the input has articles without an integer `id` (older
input format), or when the unread set cannot be read from the DB. A failed `read` does not abort the rest;
stdout gets `read: N marked, M skipped (already read or gone), K failed` and the exit code is 1 only if any
`read` command errored. Note there is no global unread-count gate any more: the race it guarded against
(bulk marking of articles outside the input) cannot happen because only cited input ids are marked.

## 7. Scheduler

**Hermes cron** (the main path):

```
cronjob_manage action=create
  name: weekly-news-brief
  schedule: "0 8 * * 1"                # every Monday 08:00
  skills: [news-brief]
  prompt: >
    Build the weekly digest per the news-brief skill, mode digest.
    NEWS_DIGEST_HOME=$HOME/.hermes/news-digest. Deliver locally, then finish.py.
```

- `cronjob_manage action=update` **replaces the prompt wholesale** — pass the full text, and do not pass
  the fields you are not changing (`skills`, `schedule`) at all.
- Delivery comes from `delivery.target`, not from assumptions; `local` = save only.
- Check after edits: read the job definition back and confirm the prompt survived in full.

**System cron** (without Hermes):

```cron
30 7 * * 1  NEWS_DIGEST_HOME=$HOME/.hermes/news-digest \
  /usr/bin/python3 $HOME/.hermes/skills/news-brief/scripts/prep.py >> $HOME/.hermes/news-digest/cache/prep.log 2>&1
```

`prep.py` in system cron only prepares the input — selection, verification and the text are the agent's work
(in Hermes cron it is the same run).

## 8. Moving files from an older layout

The skill reads and writes under `$NEWS_DIGEST_HOME` (`config.yaml`, `interests.md`,
`feedback.md`, `cache/*`). Additionally it opens the reader SQLite DB at `sources.bw_db`
(default `~/.blogwatcher-cli/blogwatcher-cli.db`) read-only (`mode=ro`) for counts and
article reads, and invokes the configured reader binary (`sources.bw_bin`, default
`blogwatcher-cli`) via an argv list without a shell — that binary's `scan`, `add` and
`read` can modify the same DB, so point `bw_db` at a dedicated database if you need
isolation; those DB writes are declared under `metadata.hermes.permissions.write`. The optional
self-check `--report` writes one new file inside the temp directory (`tempfile.gettempdir()`) only,
also declared. Nothing else outside `$NEWS_DIGEST_HOME` is read or written. If older profile or
history files sit elsewhere, copy them in yourself:

```bash
mkdir -p "$NEWS_DIGEST_HOME/cache"
# replace the sources with your own older files if you have them
cp /path/to/old/interests.md "$NEWS_DIGEST_HOME/interests.md"
cp /path/to/old/feedback.md  "$NEWS_DIGEST_HOME/feedback.md"
cp /path/to/old/cache/state.json "$NEWS_DIGEST_HOME/cache/" 2>/dev/null || true
```

**One thing you will have to create: `config.yaml`.** Without it `prep.py` exits with code 2 and reads
nothing — that is protection against someone else's profile, not a breakage. `config.yaml` is never
imported automatically: copy `assets/config.example.yaml` and fill it in (§4, §5).

What is worth checking after moving files:
1. Numbers: `cap`, `security_ceiling` and quotas live in `config.yaml` only. A line carrying a number in
   `feedback.md` is ignored (see `assets/feedback.example.md`).
2. Sections: list the section names you want, in order, in `sections`.
3. `state.json`: if the file has the older key `seen_js_issues`, it is read as `seen_issue_ids`.
4. A run: `prep.py` → digest → `finish.py`.

## 9. Post-install check

```bash
cd "$SKILL_DIR"                                        # the skill directory, §1
python3 scripts/news_sim_check.py; echo "exit=$?"      # must be exit=0
python3 scripts/news_sim_check.py --cap 5 --ceiling 1; echo "exit=$?"   # also 0, different output
python3 scripts/prep.py --print-config | head -20      # the config reads; exit 2 = invalid config
python3 scripts/prep.py                                # input created
python3 scripts/finish.py --help >/dev/null; echo $?   # 0
```

The two `news_sim_check.py` runs with different `--cap`/`--ceiling` must print different `A:/B:/C:` lines;
if there is no difference, the check is not wired to the config. `--print-config` is now a real
validation: an invalid `config.yaml` gives exit 2 naming the key, not a neat JSON of defaults.

The `prep.py` step only makes sense after init (§4): without `config.yaml` it deliberately exits with code 2
and reads nothing. That is not an install failure — it is protection against someone else's profile.

## 10. If it does not work

The scripts read `language`/`labels` but never render digest text; their own stderr messages are plain English. Match on the key part (the quoted term, the exit code).

| Symptom | Cause | Fix |
|---|---|---|
| `prep: ... missing — init needed` (exit 2) | no `config.yaml` | init (§4) or `cp "$SKILL_DIR/assets/config.example.yaml" "$NEWS_DIGEST_HOME/config.yaml"` |
| `config.yaml` is there, but numbers/sections look "default" | no PyYAML | `python3 -m pip install pyyaml` |
| `prep: PyYAML required to read config.yaml ...` (exit 2) | no `yaml` while `config.yaml` exists | `python3 -m pip install pyyaml` — the script fails closed and reads nothing |
| `warning — unknown config key` | a typo in a key | compare with the §5 table |
| `invalid config — cap: an integer ≥ 1` (exit 2) | zero, a fractional value, a string or `cap ≤ 0` | set an integer ≥ 1 (§5); `security_ceiling` cannot be greater than `cap` |
| `invalid config — sources.adapter: blogwatcher or none` (exit 2) | `rss` or a typo in the adapter | `blogwatcher` or `none`; direct feed URLs — the `rss-feeds` skill, modes `topic`/`urls` |
| `read skipped: adapter ... — not blogwatcher` | adapter `none`, the reader's queue is not the run's source | normal: archive written, nothing marked read |
| `read skipped: input has articles without an integer id` | the input is from an older skill version | normal: archive written, nothing marked; re-run `prep.py` to rebuild the input with ids |
| `read: N marked, M skipped (already read or gone), K failed` | summary of per-article marking | if `K > 0`, `finish.py` exits 1; the archive is already written, re-run `finish.py` or mark the failed ids by hand |
| `ERROR reading the blogwatcher DB` | wrong `sources.bw_db`, or the reader never ran `scan` | `blogwatcher-cli scan`, check the path |
| `scan: skipped (nothing ...)` | wrong `sources.bw_bin` | `command -v blogwatcher-cli`, write the path in |
| `finish: bw not found or not executable ... — nothing marked read` | `sources.bw_bin` does not exist or is not executable | fix the path or use `--no-read-all` |
| `read skipped: ... cites none of the input's article URLs` | the archive is not this run's brief | archive the real digest, or pass `--no-read-all` |
| digest empty / few items | no unread items | check `unread_count` in `cache/input_*.json` |
| items are stale | `generated_at` older than `freshness_hours` | re-run `prep.py` |

## 11. Small things that trip you up easily

- **`bw_db` is passed explicitly by the scripts** (`blogwatcher-cli --db PATH scan` and `... read <id>`). Previously `scan` went to the default DB while a different one was read — the queue was never cleared.
- **Freshness is enforced by `finish.py`**, not by the agent: a stale input is neither archived nor marked read. The threshold is `freshness_hours`; the exit code is **3** (separate from 0/1/2) so that cron/watchdog can tell "digest not delivered" from a normal run. When there is no input at all (`topic`/`urls`, or `adapter: none` without `prep.py`), the check does not apply and the archive is written.
- **`--date`** in both scripts sets the archive name and expects `cache/input_<date>.json`; a custom `--date` without the matching input silently disables marking read.
- **Script messages**: stderr diagnostics from the scripts are plain English; `language`/`labels` control the digest text written by the agent.
- **`quotas.*.pattern` must be in the language of your feeds.** The template carries English substrings; with `language: uk` `prep.py` warns that the quotas are idling.
- **Switching `none` → `blogwatcher`**: write `sources.adapter: blogwatcher` and `sources.bw_bin` (or leave it empty for PATH) — nothing else changes, `interests.md`/`feedback.md` stay the same.
- **`digest` without a reader**: `prep.py` produces an empty input, so the agent collects the articles itself (`web_search`, `rss-feeds`, links handed over) and no footer is printed.
- **No `sources` in the config** → the default DB `~/.blogwatcher-cli/...` is read; `prep.py` warns about it. If there is no reader, write `sources.adapter: none`.

## 12. Feeds from topics (`feeds.py`)

```bash
python3 $SKILL_DIR/scripts/feeds.py list              # config vs reader
python3 $SKILL_DIR/scripts/feeds.py sync              # plan
python3 $SKILL_DIR/scripts/feeds.py sync --apply      # add what is missing
python3 $SKILL_DIR/scripts/feeds.py selftest          # no network, no DB
```

- The block in `config.yaml`: `feeds: {auto_sync: true, feeds: [{name, url, topic}]}`. `url` is the feed's own address, not the site page. Neutral example:

  ```yaml
  feeds:
    auto_sync: true
    feeds:
      - {name: "BBC World", url: "https://feeds.bbci.co.uk/news/world/rss.xml", topic: "world"}
      - {name: "Ars Technica", url: "https://feeds.arstechnica.com/arstechnica/index", topic: "technology"}
      - {name: "Hacker News", url: "https://news.ycombinator.com/rss", topic: "tech/ai"}
  ```
- `prep.py` calls the sync itself whenever the fingerprint of `interests.md` + `feeds.feeds` changes (`cache/feeds_state.json`). Topics changed → the next run adds the feeds with no manual commands.
- The script only ADDS. Removal is manual: drop it from the config and run `blogwatcher-cli remove "<name>" -y`.
- **Hosts that refuse to serve a feed to a non-browser client** (verified): `link.springer.com/search.rss?...` → 303 `cookies_not_supported`; `www.nature.com/npj*.rss` → 303 to a cookie redirect; Wiley (`onlinelibrary.wiley.com/feed/...`) and SAGE (`journals.sagepub.com/rss/...`) → 403 Cloudflare; `pubmed.ncbi.nlm.nih.gov/?format=rss` → serves HTML; `connect.medrxiv.org/feed/...` → 404. For these topics pick an alternative.
- **Feeds that work out of the box** (the neutral example above): `feeds.bbci.co.uk/news/world/rss.xml`, `feeds.arstechnica.com/arstechnica/index`, `news.ycombinator.com/rss`.
- Check a new URL before adding it: open it with the agent's web tools (`web_extract`) — it must show
  `<item>`/`<entry>` feed entries, not an HTML page; an HTML page means the URL is not a feed.
