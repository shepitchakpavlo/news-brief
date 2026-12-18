# news-brief

A Hermes Agent skill for a **personal news brief**: it clusters raw articles by event, ranks them by real impact on the reader, keeps a strict slot budget with candidate quotas, and formats a short scannable digest.

**Disclosure — per-article read state**: after a `digest` is delivered, `scripts/finish.py` archives the brief and, by default, marks only the input articles actually cited in the brief as read — one `read <id>` call per article id, checked against the input's ids and still unread on one DB handle — so articles arriving after prep are never touched. No bulk `read-all` is ever issued. Archive without marking anything read with `--no-read-all`. The guard in `finish.py` skips marking unless the adapter is `blogwatcher`, the input exists and carries article URLs with integer ids, and the brief cites at least one of those URLs.

## Permissions and side effects

- **Env vars read**: `NEWS_DIGEST_HOME`, `NEWS_DIGEST_INPUT` only (plus `PATH` to resolve the reader binary). No script imports an HTTP client; network access happens only through the agent's web tools.
- **Files read/written**: profile/config/cache files under `$NEWS_DIGEST_HOME` (`config.yaml`, `interests.md`, `feedback.md`, `cache/*`); the reader SQLite DB at `sources.bw_db` (default `~/.blogwatcher-cli/blogwatcher-cli.db`) is opened read-only by the scripts and **written through the reader binary** (`feeds.py sync --apply` → `add`, `prep.py` → `scan`, `finish.py` → one `read <id>` per cited article); the optional self-check `--report` writes one new file inside the temp directory (`tempfile.gettempdir()`) only. Nothing else outside `$NEWS_DIGEST_HOME` is read or written.
- **Subprocess**: the configured reader binary (`sources.bw_bin`, default `blogwatcher-cli`) via an argv list, no shell, validated as an executable file first.
- **Declared tool scope**: `allowed-tools: "Bash, Read, Write, WebFetch, WebSearch"` and `metadata.hermes.permissions` (env: `NEWS_DIGEST_HOME`, `NEWS_DIGEST_INPUT`, `PATH`; read `$NEWS_DIGEST_HOME/**` + `~/.blogwatcher-cli/blogwatcher-cli.db`; write `$NEWS_DIGEST_HOME/**`, `~/.blogwatcher-cli/blogwatcher-cli.db` (default `sources.bw_db`), `$TMPDIR/**` (self-check `--report`); exec `blogwatcher-cli`) in `SKILL.md`.
- Nothing runs on a schedule unless the user creates the scheduler job themselves; the data files are written only on the user's explicit init request in their own data directory.

## What it does

- **Clusters by event, not by headline** — same entity + same number/date + same verb = one cluster, across languages.
- **Four impact tiers** — 🔴 High, 🟡 Medium, 🟢 Trend, 🟣 Signal/Re-check, plus an optional 🟡+ niche level.
- **Slot budget with quotas** — `cap` over all sections; a candidate-level FX/finance quota and a hard security ceiling (`security_ceiling`), with an explicit arbiter and three concession cases.
- **Verification budget** — only the top `cap + 2` clusters get `web_extract`; a fallback ladder (`web_search` on the exact headline + domain → marked unverified) covers extraction failures. No raw HTTP from Bash or scripts: network access goes only through the agent's web tools.
- **Feedback rules** — `+` / `-` / `~` lines in `feedback.md` tune the profile; numbers live only in `config.yaml`.
- **Feeds derived from topics** — `prep.py` auto-syncs RSS/Atom feeds for new topics into a `blogwatcher` reader (`sources.adapter: blogwatcher | none`).
- **Self-check** — `scripts/news_sim_check.py` replays the three canonical slot-arithmetic scenarios; `scripts/feeds.py selftest` validates feed diffing.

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
├── SKILL.md                        # modes, init, config resolution, finalizing, self-check
├── references/setup.md             # install, config keys, scheduler wiring, language bundles
├── references/config.md            # normative config precedence, keys, validation rules
├── references/feeds.md             # normative feeds-from-topics rules
├── references/pipeline.md          # normative pipeline rules (cluster, rank, verify, fallback)
├── references/slot-budget.md       # normative slot-budget rules (quotas, cuts, refill)
├── references/output-format.md     # normative output-format rules (layout, footer)
├── assets/                         # config / interests / feedback templates
└── scripts/
    ├── prep.py                     # CLI: scan + build cache/input_<date>.json
    ├── prep_config.py              # config load/merge
    ├── prep_validate.py            # config validation rules
    ├── prep_input.py               # reader DB access + input JSON assembly
    ├── finish.py                   # archive + mark cited articles read by id
    ├── feeds.py                    # feeds derived from topics (list/sync/selftest)
    ├── reader_env.py               # env vars + reader binary resolution
    ├── news_sim_check.py           # slot-arithmetic self-check
    └── news_sim_lib.py             # synthetic fixtures for the self-check
```

## Requirements

- Python 3.9+
- `PyYAML` (required: if `config.yaml` exists and PyYAML is missing, `prep.py` exits 2 fail-closed instead of applying defaults)
- `blogwatcher-cli` only if `sources.adapter: blogwatcher`; with `adapter: none` the agent collects articles itself

## License

MIT — see [LICENSE](LICENSE).
