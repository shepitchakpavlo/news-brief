# Output Format

- **Language and UI strings**: `language` selects the label bundle; every user-visible string (section headings, badge words, `labels.fact`, `labels.so_what`, `labels.source`, `labels.unverified`, footer formula and the concession lines) comes from `labels.*` in `config.yaml`, never from a literal in this skill. `language` and `labels` are consumed by the AGENT, not by the scripts. The shipped example (`assets/config.example.yaml`) is the `uk` bundle; the `en` bundle is in `references/setup-config.md §5`; any other language → write the strings yourself into `labels`.
- **Sections**: the `sections` list from `config.yaml`, in its order; omit empty sections. The FIRST configured section carries the empty-streak rule: before concluding `labels.no_items`, explicitly check EVERY candidate touching money, obligations, permits and deadlines; only then write the section off and bump `laws_empty_streak` — 3 empty runs in a row → add a line to the proposals section. `labels.no_items` is rendered in exactly ONE case: the FIRST configured section empty; every other empty section is omitted, never gets `no_items`.
- **Fixed extra sections** (from leftover slots; omit in `topic`/`urls` unless asked), rendered AFTER the configured sections in this order — names from `labels.sections`:
  - `labels.sections.out_of_profile` — max 1 major signal outside the profile.
  - `labels.sections.recheck` — max 1 high-impact item from an excluded topic. This is the ONE sanctioned exception to the "drop exclusions" rule: publishing an excluded topic here is deliberate and must be visible as such, never smuggled into a normal section. Dedup by `seen_topics` (state below).
  - `labels.sections.proposals` — conditional, one rule only: appears if a clear signal drift is detected **OR** `laws_empty_streak` ≥ 3. No other trigger. It is a text block that consumes no slot and does not affect `X` or the footer.
- **Item layout** (scannable — badge + bold lead, tight metadata, clear consequence):
  ```markdown
  - 🔴 **<lead>** — **<labels.fact>** 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences of concrete consequences (for the reader, companies, the country).
  ```
  If the body is unconfirmed — same layout with `labels.unverified` right after the badge and no categorical `labels.fact`:
  ```markdown
  - 🔴 **<lead>** <labels.unverified> — per the source: 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences, with the same hedge.
  ```
- **Footer**: use `result.footer.formula` verbatim — it is `labels.footer.formula` with `{X}` items published, `{K}` clusters after dedup, `{Y}` input articles, `{Z}` relevant clusters (surviving exclusion filtering PLUS every out-of-profile/re-check candidate supplied — counted whether or not published), `{Z_minus_X}` = `Z − X` substituted. Check before delivering: `dropped = Z − X` and `X ≤ Z ≤ K ≤ Y`; never mix articles and clusters. Only the labels translate; symbols never change. **In `topic`/`urls` modes, and with `sources.adapter: none`, there is no input cache/cluster pool: omit the footer entirely** — never invent attrition numbers.
- **Concession line**: `result.concession_line` is non-null → put it on its own line right after the formula, one line, never folded in, never omitted. It is rendered by `slots.py` from `labels.footer.*`; precedence and cases live in `references/slot-budget.md` (single owner). Nothing conceded → no line.

## State — `$NEWS_DIGEST_HOME/cache/state.json`

Written by the agent after delivery + marking (never before), `digest` only, created if missing:

```json
{"seen_topics": ["<topic keys of last 5 🔁 items, newest first>"],
 "seen_issue_ids": ["<niche issue ids already covered>"],
 "laws_empty_streak": 0}
```

- `seen_topics` — the ONE dedup rule for 🔁: topic key = the exclusion line in `interests.md` (or the `-` rule in `feedback.md`) that matched, trimmed + lowercased. Match against the array → do not publish and do not add; after publishing insert at front and truncate to 5 (keep the window at 5 so an old topic can come back).
- `seen_issue_ids` — niche dedup; `quotas.niche.seen_key` renames this key (when set read/write ONLY that key; legacy `seen_js_issues` is read as `seen_issue_ids` when the new key is absent). Niche issue id = normalized canonical URL (trimmed, lowercased, scheme + `www.` + trailing slash/query/fragment stripped) or `lower(title)|YYYY-MM-DD` when no URL. Only a new issue becomes a `tier: niche` candidate.
- `laws_empty_streak` — consecutive runs with the FIRST configured section empty: +1 when empty, reset to 0 when something is published; at 3 → proposals line. It means "the first section", not "laws".
- With `sources.adapter: none` there is no read state; still write `state.json` (`seen_issue_ids` stays `[]`).
