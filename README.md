# news-brief

A Hermes Agent skill for a **personal news brief**: it clusters raw articles by event, ranks them by real impact on the reader, keeps a strict slot budget with candidate quotas, and formats a short scannable digest.

**Disclosure — per-article read state**: after a `digest` is delivered, `scripts/finish.py` archives the brief and, by default, marks only the input articles actually cited in the brief as read — one `read <id>` call per article id, checked against the input's ids and still unread on one DB handle — so articles arriving after prep are never touched. No bulk `read-all` is ever issued. Archive without marking anything read with `--no-read-all`. The guard in `finish.py` skips marking unless the adapter is `blogwatcher`, the input exists and carries article URLs with integer ids, and the brief cites at least one of those URLs.

## Permissions and side effects

- **Env vars read**: `NEWS_DIGEST_HOME`, `PATH` (reader binary lookup), `HOME`, `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, `TMPDIR`, `TEMP`, `TMP` (all in `scripts/reader_env.py`) — declared in `SKILL.md` → `metadata.hermes.permissions` and `Permissions and side effects`. No script imports an HTTP client; network access happens only through the agent's web tools.
- **Files read/written**: exact declared scope in `SKILL.md` → `Permissions and side effects` / `metadata.hermes.permissions`: `$NEWS_DIGEST_HOME/**` (config, profile, cache); the reader SQLite DB at `sources.bw_db` (default `~/.blogwatcher-cli/blogwatcher-cli.db`), opened read-only and **written through the reader binary** (`feeds.py sync --apply` → `add`, `prep.py` → `scan`, `finish.py` → one `read <id>` per cited article); `$TMPDIR/**` (`--file` input is restricted to the data dir or temp dir; self-check `--report` writes one new file there). No legacy profile or migration reads; no files outside `$NEWS_DIGEST_HOME` are copied or overwritten.
- **Feeds (user-supplied only)**: only `https://` URLs the user supplied and confirmed verbatim in the current request are written to `feeds.feeds` and added; the agent never chooses, discovers or auto-subscribes feeds, and never overwrites an existing setup file.
- **Subprocess**: the configured reader binary (`sources.bw_bin`, default `blogwatcher-cli`) via an argv list, no shell, validated as an executable file first.
- **Declared tool scope**: `allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"` and `metadata.hermes.permissions` (env: `NEWS_DIGEST_HOME`, `PATH`, `HOME`, `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, `TMPDIR`, `TEMP`, `TMP`; read `$NEWS_DIGEST_HOME/**`, `$TMPDIR/**`, `~/.blogwatcher-cli/blogwatcher-cli.db`; write `$NEWS_DIGEST_HOME/**`, `~/.blogwatcher-cli/blogwatcher-cli.db` (default `sources.bw_db`), `$TMPDIR/**` (self-check `--report`); exec `blogwatcher-cli`) in `SKILL.md`.
- Nothing runs on a schedule unless the user creates the scheduler job themselves; the data files are written only on the user's explicit init request in their own data directory.

## What it does

- **Clusters by event, not by headline** — same entity + same number/date + same verb = one cluster, across languages.
- **Impact tiers** — 🔴 High, 🟡+ Elevated (optional `quotas.niche`), 🟡 Medium, Signal/Re-check (🧪/🔁), 🟢 Trend; deterministic ranked order feeds `scripts/slots.py`.
- **Slot budget with quotas** — single source of truth `scripts/slots.py` (schemas in `assets/slots-*.schema.json`): `cap` over all sections; FX/finance and security quotas with `security_ceiling`, explicit arbiter, refill and concession line rendered from `labels.footer.*`.
- **Verification budget** — only the top `cap + 2` clusters get `web_extract`; a fallback ladder (`web_search` on the exact headline + domain → marked unverified) covers extraction failures. No raw HTTP from Bash or scripts: network access goes only through the agent's web tools.
- **Feedback rules** — `+` / `-` / `~` lines in `feedback.md` tune the profile; numbers live only in `config.yaml`.
- **Feeds (user-supplied, proposal-only)** — the agent may propose names and exact `https://` URLs with the user's confirmation; only URLs the user supplied and confirmed verbatim are written to `feeds.feeds` and auto-synced into a `blogwatcher` reader (`sources.adapter: blogwatcher | none`).
- **Self-check** — `scripts/news_sim_check.py` runs the compact shipped contract check (slots scenarios, config validation, exact-URL per-id citation regressions, https-only feed validation + `feeds.py selftest`); the full 5000-run fuzz/differential contract suite and five mutation harnesses live in repo `dev/` and are never bundled.

No personal data ships in the skill: reader profile, topics, language, sections and numbers come from `$NEWS_DIGEST_HOME` (default `~/.hermes/news-digest`), created on first run by the guided `init` flow.

## Install

```bash
hermes skills tap add shepitchakpavlo/news-brief
hermes skills install shepitchakpavlo/news-brief/news-brief -y
```

Or clone and wire `skills.external_dirs`:

```bash
git clone https://github.com/shepitchakpavlo/news-brief ~/programming/news-brief
```

## Layout

```
skills/news-brief/
├── SKILL.md                        # workflow, init, permissions, finalizing, pointers
├── references/setup.md             # install, config keys, scheduler, exit codes, troubleshooting
├── references/config.md            # config precedence + validation contract (owner: news_config.py)
├── references/feeds.md             # feeds-from-topics rules
├── references/pipeline.md          # pipeline judgment (cluster, rank, verify, fallback)
├── references/slot-budget.md       # slot-budget contract (owner: slots.py)
├── references/output-format.md     # output format, labels, footer, state.json
├── assets/
│   ├── config.example.yaml         # authoritative defaults (uk labels)
│   ├── interests.example.md / feedback.example.md
│   └── slots-input.schema.json / slots-output.schema.json
└── scripts/                        # every module < 8 KB
    ├── digest.py                   # single entry: prep|select|finish (ORDER/LIFECYCLE/EXIT_CODES)
    ├── prep.py, prep_input.py, prep_warn.py, prep_scan.py
    ├── slots.py, slots_core.py, slots_select.py, slots_quota.py, slots_result.py
    ├── finish.py, finish_life.py, finish_mark.py      # per-article `read <id>` (no read-all)
    ├── feeds.py, feeds_core.py
    ├── news_config.py, news_defaults.py, news_validate.py,
    │   news_validate_quotas.py, news_validate_feed.py, news_util.py
    ├── reader_env.py, reader_bin.py                   # single env helper + validated binary
    ├── news_sim_check.py, news_selfcase.py            # compact shipped self-check (< 8 KB each)
```

Dev-only tooling (never published): `dev/contract/` (full contract modules) and `dev/harnesses/`
(five mutation harnesses); run `python3 dev/run_contract.py [--light]`.

## Requirements

- Python 3.9+
- `PyYAML` (required: if `config.yaml` exists and PyYAML is missing, every script exits 2 naming `yaml` and the interpreter, never applying silent defaults)
- `blogwatcher-cli` only if `sources.adapter: blogwatcher`; with `adapter: none` the agent collects articles itself

## License

MIT — see [LICENSE](LICENSE).
