# Config Resolution

Owner: `scripts/news_config.py` (`DEFAULTS` = `assets/config.example.yaml`, `validate()` = canonical error list; `prep.validate` is a re-export). Full key table, types and defaults: `references/setup-config.md §5`. `prep.py`, `slots.py`, `finish.py`, `feeds.py` and `digest.py` all go through this one loader/validator — no script re-declares a default or re-parses `config.yaml` on its own.

## Precedence of judgment rules (agent, not scripts)

1. **Inline prompt overrides** — explicit topic, language, section list, or cap given for this run.
2. **`$NEWS_DIGEST_HOME/feedback.md`** — standing `+` boost / `-` drop / `~` soften. A `-` line beats an active interest.
3. **`$NEWS_DIGEST_HOME/interests.md`** — active topics, priorities, exclusions.
4. **Ad-hoc fallback** — for a `topic`/`urls` request unrelated to the profile, group dynamically by sub-topic instead of forcing profile sections.

Only lines under `## Правила` are rules (heading stays literal even for non-`uk` profiles); `## Приклади` / `## Журнал` are ignored. Signs: `+` boost, `-` drop (beats an active interest), `~` soften (published only from leftover slots). Numbers never come from `feedback.md` — only `config.yaml`.

## Loading and validation (code contract)

- Missing key → default from `assets/config.example.yaml`; unknown top-level/nested key → warning on stderr, never an error.
- Wrong type/out-of-range → exit 2 naming the key (`cap` int ≥ 1, `security_ceiling` int ≥ 1 and ≤ `cap`, `freshness_hours` finite > 0, `sections` non-empty list without `<…>`, `sources.adapter` `blogwatcher`|`none`, `quotas.security.max_slots == security_ceiling`, `quotas.niche.max_slots == 1` with non-empty `seen_key`, `labels.footer.*` placeholders exact, `feeds.feeds` list of `{name, url, topic?}`).
- `config.yaml` present without PyYAML → exit 2 naming the `yaml` module and `sys.executable`, never silent defaults.
- `scan`, feed auto-sync and `read <id>` require `sources.adapter` written **explicitly** in `config.yaml`; a defaults-only config stays read-only.
- **`cap` is a maximum over ALL sections combined, not a target**; fewer relevant items → publish all.
- Paths: `$NEWS_DIGEST_HOME/config.yaml`, `interests.md`, `feedback.md`, `cache/input_YYYY-MM-DD.json`, `cache/YYYY-MM-DD.md`, `cache/state.json`. If `NEWS_DIGEST_HOME` is unset, use `~/.hermes/news-digest` and say so once.
