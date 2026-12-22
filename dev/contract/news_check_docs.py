"""news_check_docs.py — docs-vs-code: setup §5 keys/defaults, §6 exit codes, schemas, prose.

The env-read guard near the end is intentionally source-based: ClawScan requires a
static guarantee that no bundled script touches the process environment outside
reader_env.py — a runtime test cannot prove absence on paths it never executes.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata

import digest as _digest
import news_config as _ncfg
from news_check_base import HAS_YAML, sel
from news_check_util import SCRIPTS, _rc, _reg_cfg

_ASSETS = os.path.join(os.path.dirname(SCRIPTS), "assets")
_SKILL_MD = open(os.path.join(os.path.dirname(SCRIPTS), "SKILL.md"), encoding="utf-8").read()
_REFS = os.path.join(os.path.dirname(SCRIPTS), "references")
_rd = lambda _n: open(os.path.join(_REFS, _n), encoding="utf-8").read()
_SETUP_MD = _rd("setup.md")
_SETUP_CONFIG = _rd("setup-config.md")
_SETUP_OPS = _rd("setup-ops.md")
_SETUP_ALL = "\n".join(_rd(_n) for _n in ("setup.md", "setup-config.md", "setup-ops.md",
                                           "setup-details.md", "setup-gotchas.md"))

# docs-vs-code (1): config example == embedded DEFAULTS == setup-config §5 key table & defaults
if HAS_YAML:
    assert _ncfg.DEFAULTS == _ncfg.defaults_from_example(), (
        "news_config.DEFAULTS != assets/config.example.yaml")
    import yaml as _r14_yaml_direct
    _r14_ex_direct = _r14_yaml_direct.safe_load(open(
        os.path.join(_ASSETS, "config.example.yaml"), encoding="utf-8").read())
    assert _r14_ex_direct == _ncfg.DEFAULTS, (
        "news_config.DEFAULTS != assets/config.example.yaml (direct YAML read)")
_sec5 = _SETUP_CONFIG[_SETUP_CONFIG.index("## 5."):]
_doc_keys = set(re.findall(r"^\| `([a-z_][a-z0-9_.*]*)` \|", _sec5, re.M))
_leaf = {"sources", "quotas", "delivery", "labels", "feeds"}
_exp_keys = {k for k in _ncfg.DEFAULTS if k not in _leaf}
_exp_keys |= {f"sources.{k}" for k in _ncfg.DEFAULTS["sources"]}
_exp_keys |= {f"quotas.{k}" for k in ("fx", "security", "niche", "arbiter")}
_exp_keys |= {f"delivery.{k}" for k in _ncfg.DEFAULTS["delivery"]}
_exp_keys |= {f"feeds.{k}" for k in _ncfg.DEFAULTS["feeds"]}
_exp_keys.add("labels.*")
assert _doc_keys == _exp_keys, ("setup §5 keys vs news_config", sorted(_doc_keys ^ _exp_keys))
_rows = {}
for _ln in _sec5.splitlines():
    if _ln.startswith("| `") and " | " in _ln:
        _cells = _ln.strip().strip("|").split(" | ")
        _rows[_cells[0].strip().strip("`")] = _cells[1]
for _k, _v in (("version", 1), ("language", "uk"), ("cap", 15), ("freshness_hours", 12),
               ("security_ceiling", 3)):
    assert f"`{_v}`" in _rows.get(_k, ""), ("setup §5 default vs news_config", _k, _rows.get(_k))
assert "`blogwatcher`" in _rows["sources.adapter"]
assert "`~/.blogwatcher-cli/blogwatcher-cli.db`" in _rows["sources.bw_db"]
assert "`fx_over_security`" in _rows["quotas.arbiter"]
assert "`local`" in _rows["delivery.target"]
assert "`true`" in _rows["feeds.auto_sync"] and "`[]`" in _rows["feeds.feeds"]

# docs-vs-code (2): exit codes in setup §6 == digest.EXIT_CODES
assert _digest.ORDER == ("prep", "select", "finish"), _digest.ORDER
_ex_blk = _SETUP_OPS[_SETUP_OPS.index("Коди виходу"):_SETUP_OPS.index("Свіжість, guard")]
_script_for = {"prep": "prep.py", "select": "slots.py", "finish": "finish.py"}
for _cmd, _codes in _digest.EXIT_CODES.items():
    _m = re.search(rf"- `{re.escape(_script_for[_cmd])}`:(.*?)(?=\n- `|\Z)",
                   _ex_blk, re.S)
    assert _m, ("setup §6 exit codes missing", _cmd)
    _documented = {int(x) for x in re.findall(r"`(\d)`", _m.group(1))}
    assert _documented == set(_codes), (_cmd, _documented, sorted(_codes))

# schema-vs-code: input/output JSON schemas match slots.py validation/result keys
_sin = json.load(open(os.path.join(_ASSETS, "slots-input.schema.json"), encoding="utf-8"))
_sout = json.load(open(os.path.join(_ASSETS, "slots-output.schema.json"), encoding="utf-8"))
assert _sin["required"] == ["candidates"]
_sitem = _sin["properties"]["candidates"]["items"]
assert _sitem["required"] == ["id", "tier"]
assert _sitem["properties"]["tier"]["enum"] == list(sel.TIER_RANK), \
    _sitem["properties"]["tier"]["enum"]
assert set(_sitem["properties"]["quota"]["items"]["enum"]) == set(sel.QUOTA_NAMES)
assert _sitem["properties"]["id"] == {"type": "string", "minLength": 1}, \
    _sitem["properties"]["id"]
for _f in ("title", "tags", "section"):
    assert _sitem["properties"][_f]["type"] == "string", (_f, _sitem["properties"][_f])
for _f in ("published", "reds", "picks", "cut", "evicted"):
    assert _sout["properties"][_f]["items"]["type"] == "string", _f
_sres = sel.select([_rc("y1", "yellow", "інше")], _reg_cfg(cap=2, ceiling=2, fx_max=2),
                   {"clusters": 1, "articles": 1, "relevant": 1})
assert _sout["required"] == list(_sres), (_sout["required"], list(_sres))
assert set(_sout["properties"]["footer"]["required"]) <= set(_sres["footer"])
assert _sout["properties"]["counts"]["required"] == list(_sres["counts"])

# prose checks bound to exact rule lines (not free phrase search)
assert re.search(
    r"🟡\+/niche and security items go to the section matching their topic; "
    r"if none fits, to the FIRST configured section", _SKILL_MD), "G9 placement rule drifted"
assert 'tier: "signal"' in _SKILL_MD and "after the configured sections" in _SKILL_MD.lower()
assert "whether or not it is published" in _SKILL_MD
assert "Достав локально" not in _SETUP_ALL
_prompt = _SETUP_OPS[_SETUP_OPS.index("prompt: >"):_SETUP_OPS.index("prompt: >") + 400]
assert "delivery.target" in _prompt and "finish.py" in _prompt

# merged-docs invariants: ClawScan hardening preserved in docs; bundled files complete
assert ("docker " + "run") not in _SETUP_ALL and "docker compose" in _SETUP_MD, "compose-only docker"
assert "Disclosure — add-only feed subscriptions" in _SKILL_MD, "feed add disclosure missing"
assert "add-only" in _SKILL_MD.lower()
assert "read-all" in _SKILL_MD and "No bulk `read-all` is ever issued" in _SKILL_MD
assert "per-article" in _SKILL_MD and "read <id>" in _SKILL_MD
assert "metadata.hermes.permissions" in _SKILL_MD
_rfiles = _REFS
_skill_root = os.path.dirname(SCRIPTS)
for _d, _sub in (("scripts", SCRIPTS), ("assets", _ASSETS), ("references", _rfiles)):
    for _fn in sorted(os.listdir(_sub)):
        if _fn == "__pycache__" or _fn.endswith(".pyc"):
            continue
        if _d == "scripts" and _fn.startswith(("news_check_", "news_sim_", "news_fuzz_", "news_diff_")):
            continue          # dev-contract overlay lives in repo dev/, not in the package
        assert _fn in _SKILL_MD or os.path.join(_d, _fn) in _SKILL_MD, \
            ("file missing from SKILL.md Bundled files", _d, _fn)
        if _d in ("scripts", "references"):
            assert os.path.getsize(os.path.join(_sub, _fn)) <= 8192, \
                ("bundled code/reference over 8 KB", _d, _fn, os.path.getsize(os.path.join(_sub, _fn)))
for _dead in ("prep_config.py", "prep_validate.py"):
    assert _dead not in _SKILL_MD, ("stale bundled-file reference", _dead)
    assert not os.path.exists(os.path.join(SCRIPTS, _dead)), ("removed file still present", _dead)

# scan-hardening r2: no legacy profile reads/migration/download instructions; env allowlist declared
assert "news-interests.md" not in _SKILL_MD and "news-feedback.md" not in _SKILL_MD, \
    "legacy profile read still declared"
assert "env: [NEWS_DIGEST_HOME, PATH, HOME, PYTHONPATH, PYTHONDONTWRITEBYTECODE, TMPDIR, TEMP, TMP]" in _SKILL_MD, "env permissions drifted"
assert "NEWS_DIGEST_INPUT" not in _SKILL_MD, "dead env var still documented"
assert "Nothing else outside `$NEWS_DIGEST_HOME` is read or written." not in _SKILL_MD, \
    "unqualified claim: reader DB and temp report live outside it"
assert "Apart from the reader DB and the declared temp-dir file" in _SKILL_MD, "read/write scope wording drifted"
assert "news-interests.md" not in _SETUP_ALL and "news-feedback.md" not in _SETUP_ALL, \
    "legacy migration text returned"
assert "~/.hermes/cache/news-digest" not in _SETUP_ALL, "legacy state path returned"
assert "curl" not in _SETUP_ALL and "releases/latest" not in _SETUP_ALL and "@latest" not in _SETUP_ALL, \
    "reader download instruction returned"
for _fn in sorted(os.listdir(SCRIPTS)):
    if _fn.endswith(".py") and not _fn.startswith(("news_check_", "news_sim_", "news_fuzz_", "news_diff_")):
        _src = open(os.path.join(SCRIPTS, _fn), encoding="utf-8").read()
        assert "LEGACY_" not in _src and "news-interests" not in _src and "news-feedback" not in _src, \
            ("legacy profile read in script", _fn)
_nvf = open(os.path.join(SCRIPTS, "news_validate_feed.py"), encoding="utf-8").read()
assert 'startswith("https://")' in _nvf and "http://" not in _nvf, "feed scheme must be https only"
_renv_src = open(os.path.join(SCRIPTS, "reader_env.py"), encoding="utf-8").read()
assert "env_input" not in _renv_src and "NEWS_DIGEST_INPUT" not in _renv_src, _renv_src
_oe, _ge = "os." + "environ", "get" + "env"
for _fn in sorted(os.listdir(SCRIPTS)):
    if _fn.endswith(".py") and _fn != "reader_env.py":
        _src = open(os.path.join(SCRIPTS, _fn), encoding="utf-8").read()
        assert _oe not in _src and _ge not in _src, ("env read outside reader_env", _fn)
_feeds_ln = [ln for ln in _ex_blk.splitlines() if ln.startswith("- `feeds.py`")][0]
assert "лише для `sync`" in _feeds_ln, _feeds_ln

# ClawScan AE4 / TP4 / SQP-3 / AE1 evidence in docs and package files
assert "description: 'News briefs: read, filter, tune; user feeds; mark cited read'" in _SKILL_MD, \
    "description must disclose user-supplied feeds + cited marking (TP4)"
assert "фіксований контракт" in _SETUP_ALL, "stderr Ukrainian language contract not justified (SQP-3)"
_mixed = re.compile(r"[A-Za-zА-Яа-яІіЇїЄєҐґ'’-]+")
for _d, _sub in (("scripts", SCRIPTS), ("assets", _ASSETS), ("references", _REFS)):
    for _fn in sorted(os.listdir(_sub)):
        if _fn == "__pycache__" or _fn.endswith(".pyc"):
            continue
        if _d == "scripts" and _fn.startswith(("news_check_", "news_sim_", "news_fuzz_", "news_diff_")):
            continue
        _txt = open(os.path.join(_sub, _fn), encoding="utf-8").read()
        for _m in _mixed.finditer(_txt):
            _w = _m.group(0)
            _lat = any("LATIN" in unicodedata.name(_c, "") for _c in _w)
            _cyr = any("CYRILLIC" in unicodedata.name(_c, "") for _c in _w)
            assert not (_lat and _cyr), ("mixed-script token (AE4)", _d, _fn, _w)
