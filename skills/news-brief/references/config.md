# Config Resolution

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

Missing key → default from `assets/config.example.yaml` (the examples are the single source of truth: an absent `sections`/`quotas` gets the example's values). Unknown key → warning, never an error. **Wrong type or out-of-range value → `prep.py` exits 2 and names the key** (e.g. `cap: 0`, `cap: "15"`, `security_ceiling > cap`, `sections: []`), because a silently accepted `cap: 0` publishes an empty brief and then marks the whole queue read. `sources.adapter` accepts only `blogwatcher` or `none`: direct RSS/Atom URLs are read by the `rss-feeds` skill in `topic`/`urls`, and `adapter: rss` is rejected with that explanation. `prep.py` requires PyYAML to read `config.yaml` — with the file present and PyYAML missing it exits 2 instead of using defaults.

**Cap rule**: `cap` is a maximum over ALL sections combined (including `🧪` and `🔁`), not a target. Fewer relevant items → publish all. Only an inline prompt can override it for one run.

Paths: `$NEWS_DIGEST_HOME/config.yaml`, `interests.md`, `feedback.md`, `cache/input_YYYY-MM-DD.json`, `cache/YYYY-MM-DD.md`, `cache/state.json`. If `NEWS_DIGEST_HOME` is unset, use the default and say so once — never fail.
