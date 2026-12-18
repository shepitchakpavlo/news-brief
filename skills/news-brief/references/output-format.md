# Output Format

## Output Format

- **Language and UI strings**: `language` selects the label bundle; every user-visible string (section headings, badge words, `labels.fact`, `labels.so_what`, `labels.source`, `labels.unverified`, footer formula labels and the three concession lines) comes from `labels.*` in `config.yaml`, never from a literal in this skill. `language` and `labels` are consumed by the AGENT, not by the scripts — `prep.py`/`finish.py` only echo them and never render text. Built-in bundles: `en` and `uk` (see `assets/config.example.yaml` for the `en` set and `references/setup.md` for the `uk` set); any other language → write the strings yourself into `labels`.
- **Sections**: the `sections` list from `config.yaml`, in its order; omit empty sections. The FIRST configured section carries the empty-streak rule: before concluding `labels.no_items`, explicitly check EVERY candidate touching money, obligations, permits and deadlines; only then write the section off and bump `laws_empty_streak` (see Finalizing) — 3 empty runs in a row → add a line to the proposals section.
- **Fixed extra sections** (from leftover slots; omit in `topic`/`urls` unless asked) — names from `labels.sections`:
  - `labels.sections.out_of_profile` — max 1 major signal outside the profile.
  - `labels.sections.recheck` — max 1 high-impact item from an excluded topic. This is the ONE sanctioned exception to the "drop exclusions" rule: publishing an excluded topic here is deliberate and must be visible as such, never smuggled into a normal section. The ONE dedup check reads `seen_topics` from `state.json`: a topic inside the last-5 window is not republished (see Finalizing).
  - `labels.sections.proposals` — conditional, one rule only: appears if a clear signal drift is detected **OR** `laws_empty_streak` ≥ 3. No other trigger.
- **Item layout** (scannable — badge + bold lead, tight metadata, clear consequence):
  ```markdown
  - 🔴 **<lead>** — **<labels.fact>** 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences of concrete consequences (for the reader, companies, the country).
  ```
  If the body is unconfirmed (fallback ladder item (2)) — same layout with `labels.unverified` right after the badge and no categorical `labels.fact`:
  ```markdown
  - 🔴 **<lead>** <labels.unverified> — per the source: 1–2 sentences, understandable without context.
    ⏱ YYYY-MM-DD · 🔗 [<labels.source>](URL)
    **<labels.so_what>** 1–2 sentences, with the same hedge.
  ```
- **Footer**: attrition stats with units spelled out for every number; never mix articles and clusters:
  `labels.footer.formula` — `picked X of K clusters (of Y articles; relevant clusters Z; dropped Z−X)`
  where `Y` = input articles, `K` = clusters after dedup (incl. cross-language), `Z` = clusters surviving exclusion filtering PLUS the out-of-profile / re-check clusters published as `🧪`/`🔁` (each counted once, so `Z` never excludes a published item), `X` = items published. Check before delivering: `dropped = Z − X` and `X ≤ Z ≤ K ≤ Y`. Only the labels translate; the symbols never change. **In `topic`/`urls` modes there is no input cache and no cluster pool, so there are no `Y`/`K`/`Z` to report: omit the footer entirely** — publish `N` items in their sections and never invent attrition numbers.
- **Concession line**: if a quota conceded, add ONE separate line right after the formula — one of the three `labels.footer.*` messages from the Slot Budget, with `security_ceiling` substituted. The cut-cluster line stays mandatory even when the refill later filled the freed slot: the concession happened at the cut and is not undone by the refill. **Precedence (iii) > (i) > (ii)**, exactly one line, never two; never fold it into the formula, never omit it when it happened.
