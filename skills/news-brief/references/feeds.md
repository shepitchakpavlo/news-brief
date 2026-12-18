# Feeds (derived from interests)

Feeds are not configured by hand and never by the user: they are a *consequence* of the topic list. `config.yaml` holds `feeds.feeds` — a list of `{name, url, topic}` where `url` is the RSS/Atom URL itself — and `scripts/feeds.py` makes the reader match that list.

- **The user never runs the sync.** `prep.py` calls `feeds.py` itself before `scan` whenever the fingerprint of `interests.md` + `feeds.feeds` changed since the last sync (`cache/feeds_state.json`). Unchanged topics → silence; new topic → the missing feeds are added and picked up by the same `scan`. `feeds.auto_sync: false` disables this.
- **When the topic list changes, the agent does three things in one pass**: (1) add feeds for each NEW topic to `feeds.feeds`, one line per source with its `topic` tag; (2) check every new URL actually serves a feed by opening it with the agent's web tools (`web_extract` must show `<item>`/`<entry>` feed entries, not an HTML page) — a broken URL silently produces an empty source, worse than a missing one; (3) run `scripts/feeds.py sync --apply` and then `scripts/prep.py`.
- **Removal needs the user's word.** `feeds.py` only ever ADDS. To drop a feed, remove it from `feeds.feeds` and run `blogwatcher-cli remove "<name>" -y` explicitly — never as a side effect of a topic edit.
- **Prefer primary research over aggregators** when both exist: journal/publisher RSS, research-desk feeds, then general science press. Political news feeds stay as they are — this block is about topic coverage, not about replacing the base set.
- **Some hosts refuse non-browser clients** (HTTP 303 to a cookie notice, `cookies_not_supported`, 403 Cloudflare). Those feeds are useless in the reader: pick another source for the same topic instead of retrying. Known offenders are listed in `references/setup.md §12`.
- **`adapter: none` → no sync.** Without a reader there is nothing to add feeds to; `feeds.py` says so and exits 0.
