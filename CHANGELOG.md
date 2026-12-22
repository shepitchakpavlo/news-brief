# Changelog

## 3.9.7 — 2026-12-21

Round-2 ClawHub scan hardening (no reader semantics changed; contract suite and all five mutation harnesses stay green):
- **Legacy profile fallback removed** (`prep_warn.py`, `prep.py`, `news_defaults.py`, `news_config.py`): `prep.py` no longer reads `~/.hermes/news-interests.md` / `~/.hermes/news-feedback.md`; only `$NEWS_DIGEST_HOME/interests.md` and `feedback.md` are read. Permissions and prose no longer declare those paths; migration section `§8` removed from `references/setup-details.md` (including the legacy `state.json` copy and overwrite-prone `cp` commands).
- **Feeds are user-supplied only, proposal-only** (`references/feeds.md`, `SKILL.md`, `references/setup-details.md §12`, `setup-config.md`, `assets/config.example.yaml`): the agent never chooses/discovers/auto-subscribes feeds; it may propose names and exact URLs and writes/subscribes only after the user confirms those exact URLs in the current request. URL validation is `https://` only (`news_validate_feed.py`), refusal text updated.
- **Install instructions no longer download binaries** (`references/setup.md`, `references/setup-details.md`): removed `curl ... /releases/latest/...`, `tar`, `go install ...@latest`, `auto-discovery` and the doc `curl -o /tmp/feed.xml`; the user installs the reader themselves. Docker stays compose-only with a pinned tag + digest.
- **Setup writes restricted in prose** (`SKILL.md` Init, `references/setup.md §4`, `setup-gotchas.md`): only on explicit user request, exclusive create, never overwrite an existing file; no template/legacy import. `$TMPDIR/**` added to `permissions.read` (the `--file` input may be a temp file); env allowlist adds `TEMP`/`TMP` (Python `tempfile.gettempdir()`).
- **Description**: `News briefs: read, filter, tune; user feeds; mark cited read`.
- Tests/harnesses: contract assertions updated for removed legacy/download/`http://` behaviour (e2e now asserts legacy files are NOT read; `news_check_docs` locks the fixes; `news_check_m4_prep` exercises `read_profile`); m3/m4 mutants that targeted removed code replaced with behavioural mutants of `read_profile` / missing-config exit code; new `build_payload` arg-vs-file test kills the I07 survivor.

## 3.9.6 — 2026-12-21

ClawHub scan hardening (no reader semantics changed; full dev contract suite and all five mutation harnesses still pass):
- **Exact citation matching (`finish_mark.py`)**: replaces `url in text` substring check with parsed Markdown link destinations + bare URL tokens outside code spans/fences, normalized (scheme/host case, default port, trailing slash) and compared for full equality. Near-collision ids (12 vs 123), URL prefixes, other query/fragment, embedded URLs and code snippets never mark an article read. Regression tests added in the dev contract suite and in the shipped compact self-check (`news_selfcase.py`).
- **Feed subscriptions disclosed as add-only write**: frontmatter description, `Disclosure — add-only feed subscriptions` and `Permissions and side effects` now state that only feeds the user listed in `config.yaml` are added (never discovered/removed), restricted to `http://`/`https://` (`news_validate_feed.py` enforces the scheme allowlist); `feeds.auto_sync: false` / `--no-scan` disables the automatic pass.
- **Declared environment allowlist (`reader_env.py`)**: removed `env_get` and `dict(os.environ)`; child env is built from the six declared variables only (`NEWS_DIGEST_HOME, PATH, HOME, PYTHONPATH, PYTHONDONTWRITEBYTECODE, TMPDIR`), all declared in `metadata.hermes.permissions.env` and the prose section.
- **Caller-selected paths restricted (`finish.py`)**: `--file` accepts only a regular non-symlink file inside `$NEWS_DIGEST_HOME` or `tempfile.gettempdir()` (outside/symlink → exit 2, no archive); archive dir symlinks refused; existing O_EXCL overwrite guard kept.
- **Published tree slimmed from 80 to 41 files**: all dev contract modules (`news_check_*`, `news_sim_*`, `news_fuzz_*`, `news_diff_*`) and mutation harnesses moved to repo-root `dev/` (gitignored `dev/_work/`), unpublished; the skill ships a compact runnable self-check (`scripts/news_sim_check.py` + `scripts/news_selfcase.py`, both < 8 KB). `references/setup.md` split into `setup.md`, `setup-config.md`, `setup-ops.md`, `setup-details.md`, `setup-gotchas.md` (each < 8 KB; no unresolved shell expressions); mixed-script tokens removed; Ukrainian stderr contract justified explicitly.
- Also fixed dev tools: `run_contract.py` runner, harnesses point at repo `dev/contract` overlay, new DB-error marking test kills FM2 mutant.

## 3.9.5 — 2026-12-21

- Publish-only fix: 3.9.4 upload was rejected by ClawHub checks (`remove_python_bytecode`): untracked `__pycache__/*.pyc` from test runs were bundled. No code changes; publish from a bytecode-free tree.

## 3.9.4 — 2026-12-21

Round-M4 gap closure (tests only; no product behavior change):
- Added contract modules `scripts/news_check_m4_prep.py`, `news_check_m4_cfg.py`, `news_check_m4_finish.py`, `news_check_m4_feeds.py`, `news_check_m4_slots.py` (wired into `news_sim_check.py`, listed in `SKILL.md`): all 19 M4 gaps (prep scan argv/errors/DB/input fields/print-config, prep warnings/reader_bin/util, config validation/unknown keys/defaults, finish archive naming/text/date/freshness/mark tail, feeds selftest/list/fingerprint/corrupt DB, slots CLI/usage/encoding/fmt/counts).
- Replaced the two suspicious M3 tests: `news_check_m3c.py` now validates actual accepted `slots.py` inputs/outputs against the shipped JSON schemas (all 3 concession keys exercised, no source regex); `news_check_m3b.py` resolves `reader_bin` via real temp `PATH` lookups for the requested binary names (no name-ignoring mock). The env-read source guard in `news_check_docs.py` stays and its docstring states why it is source-based (ClawScan static guarantee).
- `news_check_util._jout()` turns malformed `--print-config` stdout into `AssertionError`; `news_check_base.plan()` turns unexpected select `ValueError` into `AssertionError` and asserts result `counts` keys, so multi-line/helper/assert paths are never `OTHER`. All five harness `classify()` count any traceback `AssertionError` as `KILLED/assert`.
- M4 harness: 96 mutants, 95 killed (all `reason=assert`, rc=1), 1 proven-equivalent survivor `SC2_zero_treated_none` (exhaustive proof in scratch `news_mutant_triage_m4.md`), 0 `OTHER`; harness_m4 runs module-targeted M4 tests first and falls back to `--light` full suite; other harnesses stay 48/54 (6 proven-equivalent), 55/55, 44/44, 63/63.

## 3.9.3 — 2026-12-21

Round-M3 gap closure (tests and docs only; no product behavior change):
- Added contract modules `scripts/news_check_m3a.py`, `news_check_m3b.py`, `news_check_m3c.py` (wired into `news_sim_check.py`, listed in `SKILL.md`): prep preflight/scan/sync/warnings/input (P02/P05/P06/P08/S01–S05/W01/W03/W04/I03/I04/I06), feeds list/sync/auto_sync/reader_bin (F04/F05/C01–C05/C07–C13/R01/R03/R04/R05), finish_life edges, niche seed, schema-vs-code drift and digest stdio (L02–L04/N03/J04/J07/J08/X41). `feeds.py selftest` surface covered.
- X41 (`digest.py` own `safe_stdio()`) is **not equivalent**: with `PYTHONIOENCODING=ascii` and a closed stderr fd, the original prints the usage line and exits 2 while the mutant exits 1 with empty stdout; the new scenario test kills it. Supersedes the 3.9.2 note.
- M3 harness 63 mutants: 63 killed, 0 survived (was 23/63); M2 harness 44/44; old harnesses 48/54 (6 proven-equivalent) and 55/55; suite runtime under 120 s on both interpreters.
- Intentional deltas vs published 3.7.2 (policy hardening of the merged redesign, verified against `main`; not regressions):
  1. `finish.py` marks nothing without an explicit `sources.adapter: blogwatcher` (base marked on the default adapter).
  2. `prep.py` uses `LEFT JOIN blogs`, so orphan articles (`blog_id NULL`) are included with `blog: ""`, matching finish's unread predicate (base's inner join dropped them).
  3. An explicit `--date` whose `input_<date>.json` is missing while other inputs exist exits 3 with no archive (base archived with rc0).
  4. Same-second archive name collision writes `<date>-<HHMMSS>-1.md` instead of overwriting the stamped file (base overwrote it).
  5. A repeated `prep.py` for a date with an existing `cache/input_<date>.json` exits 2 instead of overwriting it (base overwrote with rc0).

## 3.9.2 — 2026-12-21

Round-M2 gap closure (tests only; no product behavior change):
- Added `scripts/news_check_m2.py` contract tests: finish without `config.yaml` keeps the default adapter read-only (explicit-adapter guard), whitespace-only brief → exit 2, naive `generated_at` treated as UTC, explicit `--date` never rolls over to an unconsumed yesterday input, `--mode topic` never rolls over, comment-only/missing/non-map config roots, and `digest.LIFECYCLE`/`EXIT_CODES` constants (no `read-all`).
- Mutation campaign M2: 44 mutants, 43 killed, 1 proven-equivalent survivor (`X41_digest_safe_stdio_dropped`); the harness classifier now counts multi-line `AssertionError` messages as assertion kills.

## 3.9.1 — 2026-12-21

Merge-audit fixes for 3.9.0 (no behavior change beyond restoring the base reader-binary guard):
- Declared the pre-v3 profile fallback (`~/.hermes/news-interests.md`, `~/.hermes/news-feedback.md`) in `metadata.hermes.permissions.read` and in the `Permissions and side effects` prose; qualified the "nothing else" claim.
- Removed the dead `NEWS_DIGEST_INPUT` env declaration and `reader_env.env_input()` (no script read it).
- Restored `prep.py` exit 2 (nothing read, state unchanged) when `sources.adapter: blogwatcher` is explicit and the reader binary is missing or not executable; the check runs before `--print-config`/`--no-scan` writes.
- Clarified `feeds.py` exit codes: `list`/`fingerprint` need no explicit `sources.adapter` (exit 0); only `sync` exits 2 without it.
- Contract suite: added regressions for the reader-binary guard, the legacy profile fallback, feeds exit-code behavior, declared permissions/env reads.

## 3.9.0 — 2026-12-21

Merged the 3.8.0 redesign (from the `hermes-skills` line) into the published 3.7.2 base. The published base layout and its scanner-driven hardening stay; the redesign's single-owner mechanisms and contract suite are ported onto them.

### Added
- `scripts/slots.py` (split into `slots_core.py`, `slots_select.py`, `slots_quota.py`, `slots_result.py`) — the single executable source of truth for slot arithmetic, quotas, cuts, refill, concession line and footer numbers.
- `scripts/news_config.py` (split into `news_defaults.py`, `news_validate.py`, `news_validate_quotas.py`, `news_validate_feed.py`, `news_util.py`) — one config loader/validator/defaults owner for `prep`, `slots`, `finish`, `feeds`, `digest`; stricter validation (version, finite freshness, ceiling ≥ 1, niche `seen_key`, quota caps vs `cap`, labels placeholders, feeds entries, unknown-key warnings); missing PyYAML → exit 2 naming `yaml` + `sys.executable`.
- `scripts/digest.py` — `prep|select|finish` entry point with `ORDER`, `LIFECYCLE`, `EXIT_CODES`.
- `assets/slots-input.schema.json`, `assets/slots-output.schema.json`.
- Contract suite: scenarios A–D + metamorphic sweeps, CLI contract, niche/pattern quotas, finish lifecycle + per-id marking, config edge cases, docs-vs-code (§5 key table, §6 exit codes, schemas), seeded invariant fuzz (`news_fuzz_check.py`), differential check vs an independent reference (`news_diff_check.py`), e2e `prep → select → finish`.
- `CHANGELOG.md`.

### Changed
- `finish.py` now combines the 3.8.0 lifecycle (`--mode digest|topic|urls`, `resolve_day` midnight rollover, exclusive archive naming, stricter stale/invalid → exit 3, explicit-adapter guard) with the 3.7.x **per-article `read <id>`** marking: only input articles whose URL is cited in the archived brief, re-checked unread on one DB handle, one `read <id>` per id; failed reads do not stop the rest (exit 1 only if any failed). No bulk `read-all` is ever issued. `--no-read-all` and exit codes 0/1/2/3 semantics kept.
- `prep.py` refuses to overwrite an existing `cache/input_<date>.json`; input articles carry `id`; `LEFT JOIN blogs` counts orphan rows exactly as `finish.py`; shared config path; validated reader binary resolver (`reader_bin.py`).
- `SKILL.md` shortened to a workflow + pointers (173 lines), keeps the `metadata.hermes.permissions` block, the "Permissions and side effects" prose and the per-article-read disclosure; references own their rules (`slot-budget.md` = selection contract, `output-format.md` = templates + state, `setup.md` = install/config/exit codes).
- `references/setup.md` rebuilt from the 3.8.0 version; Docker uses `compose.yaml` with a pinned tag+digest (no `docker run`); read-all wording replaced by per-id marking.
- `assets/config.example.yaml` is the `uk` default bundle = `news_config.DEFAULTS`; `en` bundle documented in `references/setup.md §5`.
- Every script module is under 8 KB; `news_sim_lib.py` split into item slices; check modules split by concern.

### Removed
- `scripts/prep_config.py`, `scripts/prep_validate.py` (superseded by `news_config.py` + modules).
- `scripts/news_sim_check.py`'s old test-local slot plan (superseded by `slots.py`).

## 3.7.2 — 2026-12-18
- Reworded the per-run bookkeeping description to clear an RA2 false positive.

## 3.7.1 — 2026-12-18
- Declared the reader-DB write scope and the temp-dir self-check report in `metadata.hermes.permissions`.

## 3.7.0 — 2026-12-18
- Per-article `read <id>` marking (no bulk `read-all`), `reader_env.py` single env helper, scripts split below 8 KB, temp-dir-only `--report`.

## 3.6.2 — 2026-12-15
- Baseline published skill (pre-merge).
