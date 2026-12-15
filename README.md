# news-brief

A Hermes Agent skill for a **personal news brief**: it clusters raw articles by event, ranks them by real impact on the reader, keeps a strict slot budget with candidate quotas, and formats a short scannable digest.

## What it does

- **Clusters by event, not by headline** — same entity + same number/date + same verb = one cluster, across languages.
- **Four impact tiers** — 🔴 High, 🟡 Medium, 🟢 Trend, 🟣 Signal/Re-check, plus an optional 🟡+ niche level.
- **Slot budget with quotas** — `cap` over all sections; a candidate-level FX/finance quota and a hard security ceiling (`security_ceiling`), with an explicit arbiter and three concession cases.
- **Verification budget** — only the top `cap + 2` clusters get `web_extract`; a fallback ladder (direct HTTP → `web_search` → marked unverified) covers extraction failures.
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
├── SKILL.md                  # the skill: modes, pipeline, slot budget, output format
├── references/setup.md       # config keys, scheduler wiring, language bundles, pitfalls
├── assets/                   # config / interests / feedback templates
└── scripts/                  # prep.py, finish.py, feeds.py, news_sim_check.py, news_sim_lib.py
```

## Requirements

- Python 3.9+
- `PyYAML` (optional but recommended: without it `config.yaml` falls back to built-in defaults)
- `blogwatcher-cli` only if `sources.adapter: blogwatcher`; with `adapter: none` the agent collects articles itself

## License

MIT — see [LICENSE](LICENSE).
