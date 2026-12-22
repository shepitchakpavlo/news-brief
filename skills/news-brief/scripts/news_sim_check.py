#!/usr/bin/env python3
"""Compact contract self-check (no network, no real data dir).

  python3 scripts/news_sim_check.py [--cap N] [--ceiling N] [--light] [--report PATH]

--report PATH writes one new report only inside tempfile.gettempdir() (exclusive,
no symlinks, exit 2 otherwise). Exit 0 = behaviour, citations, config, feeds agree.
The full fuzz/differential and mutation suites live in repo dev/ (not bundled).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import feeds  # noqa: E402
import feeds_core  # noqa: E402
import news_config as ncfg  # noqa: E402
from news_selfcase import check_citation  # noqa: E402
from news_validate_feed import validate_feeds  # noqa: E402
import slots  # noqa: E402

FOOTER_FORMULA = ("відібрано {X} з {K} кластерів (зі {Y} статей; "
                  "релевантних кластерів {Z}; відсіяно {Z_minus_X})")


def _report_dest(raw):
    tmp = Path(tempfile.gettempdir()).resolve()
    p = Path(raw).expanduser()
    if not p.is_absolute() or p.is_symlink() or p.exists():
        return None
    parent = p.parent.resolve()
    if parent != tmp and tmp not in parent.parents:
        return None
    if not parent.is_dir():
        return None
    return p


def _cfg(cap, ceiling, fx_max=2, fx_min=1, sec_min=1, niche=False):
    q = {"fx": {"pattern": ["курс", "грн"], "min_slots": fx_min, "max_slots": fx_max},
         "security": {"pattern": ["обстріл"], "min_slots": sec_min, "max_slots": ceiling},
         "arbiter": "fx_over_security"}
    if niche:
        q["niche"] = {"pattern": ["реліз"], "min_slots": 0, "max_slots": 1,
                      "seen_key": "seen_issue_ids"}
    return {"cap": cap, "security_ceiling": ceiling, "quotas": q,
            "labels": ncfg.DEFAULTS["labels"]}


def _c(i, tier, title="", quota=None):
    d = {"id": i, "tier": tier, "title": title, "tags": ""}
    if quota is not None:
        d["quota"] = quota
    return d


def _invariants(cands, cfg, counts, r):
    assert len(r["published"]) <= cfg["cap"]
    assert set(r["published"]) == set(r["reds"]) | set(r["picks"])
    assert not (set(r["cut"]) & set(r["published"])) and not (set(r["evicted"]) & set(r["published"]))
    assert r["counts"]["security"] <= cfg["security_ceiling"]
    assert r["counts"]["fx"] <= cfg["quotas"]["fx"]["max_slots"]
    assert r["footer"]["X"] == len(r["published"])
    assert r["footer"]["X"] <= r["footer"]["Z"] <= r["footer"]["K"] <= r["footer"]["Y"]
    assert "{" not in r["footer"]["formula"]
    if cfg.get("quotas", {}).get("niche"):
        assert r["counts"]["niche"] <= 1
    for f in ("published", "reds", "picks", "cut", "evicted", "concession",
              "concession_line", "footer", "counts"):
        assert f in r, f
    return r


def _select(cands, cfg):
    counts = {"clusters": len(cands), "articles": len(cands), "relevant": len(cands)}
    return _invariants(cands, cfg, counts, slots.select(cands, cfg, counts))


def check_slots(cap, ceiling):
    a = {"id": "r1", "tier": "red", "title": "Обстріл енергетики", "tags": ""}
    b = {"id": "f1", "tier": "yellow", "title": "Курс: 45 млрд грн", "tags": ""}
    c = {"id": "y1", "tier": "yellow", "title": "Інше", "tags": "тариф грн"}
    d = {"id": "n1", "tier": "niche", "title": "Реліз продукту", "tags": ""}
    r = _select([a, b, c, d], _cfg(max(cap, 4), max(ceiling, 1), niche=True))
    assert r["counts"]["fx"] == 2 and r["counts"]["security"] == 1 and r["counts"]["niche"] == 1, r
    r = _select([_c("s1", "red", "обстріл"), _c("s2", "red", "обстріл"), _c("y1", "yellow", "інше")],
                _cfg(3, 1))
    assert r["cut"] == ["s2"] and r["concession"] == {
        "key": "quota_cluster_cut", "reason_key": "ceiling_reason"}, r
    r = _select([_c("n1", "niche", "реліз"), _c("y1", "yellow", "інше"),
                 _c("f1", "yellow", "курс")], _cfg(2, 2, niche=True))
    assert r["published"] == ["n1", "f1"] and r["counts"]["niche"] == 1, r
    for bad in ([{"id": "x", "tier": "bogus"}],):
        try:
            slots.select(bad, _cfg(2, 1), {"clusters": 1, "articles": 1, "relevant": 1})
        except ValueError:
            pass
        else:
            raise AssertionError("bad tier accepted")
    try:
        slots.select([_c("y", "yellow", "інше")], _cfg(2, 1),
                     {"clusters": 5, "articles": 1, "relevant": 1})
    except ValueError:
        pass
    else:
        raise AssertionError("counts ordering X<=Z<=K<=Y not enforced")
    r = slots.select([_c("y", "yellow", "інше")], _cfg(2, 1),
                     {"clusters": 1, "articles": 1, "relevant": 1})
    assert list(r["counts"]) == ["fx", "security", "niche"]
    assert r["footer"]["formula"].startswith("відібрано 1 з 1 кластерів"), r
    assert FOOTER_FORMULA.format(**r["footer"]) == r["footer"]["formula"]
    return {"A": 1, "B": 2, "C": 3, "D": 4}


def check_config():
    if ncfg.yaml is not None:
        assert ncfg.defaults_from_example() == ncfg.DEFAULTS, "defaults drift from example"
    assert ncfg.validate(ncfg.DEFAULTS) == []
    bad = json.loads(json.dumps(ncfg.DEFAULTS))
    bad["cap"] = 0
    assert any("`cap`" in e for e in ncfg.validate(bad))
    bad = json.loads(json.dumps(ncfg.DEFAULTS))
    bad["sources"]["adapter"] = "rss"
    assert any("sources.adapter" in e for e in ncfg.validate(bad))
    assert validate_feeds({"feeds": [{"name": "A", "url": "ftp://x/feed"}]}), "scheme allowlist"
    assert validate_feeds({"feeds": [{"name": "A", "url": "http://a/feed"}]}), "https only"
    assert validate_feeds({"feeds": [{"name": "A", "url": "https://a/feed"}]}) == []
    from reader_env import ALLOWED_ENV, env_map
    assert set(env_map()) <= set(ALLOWED_ENV), "env_map must only return declared vars"


def check_feeds():
    w = feeds_core.wanted({"feeds": {"feeds": [{"name": "A", "url": "https://a/feed"},
                                               {"name": "B", "url": "https://b/feed/", "topic": "t"}]}})
    assert [x["url"] for x in w] == ["https://a/feed", "https://b/feed/"], w
    assert w[1]["topic"] == "t" and w[0]["name"] == "A"
    assert feeds_core.wanted({"feeds": {"feeds": "https://x/feed"}}) == []
    assert feeds_core.wanted({"feeds": {"feeds": [{"name": "no-url"}]}}) == []
    rc = feeds.selftest()
    assert rc == 0, rc


def main(argv=None):
    ap = argparse.ArgumentParser(description="news-brief compact contract self-check")
    ap.add_argument("--cap", type=int, default=15)
    ap.add_argument("--ceiling", type=int, default=3)
    ap.add_argument("--light", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    if a.cap < 2 or a.ceiling < 1 or a.ceiling > a.cap:
        ap.error("--cap ≥ 2, --ceiling ≥ 1, --ceiling ≤ --cap")
    dest = None
    if a.report is not None:
        dest = _report_dest(a.report)
        if dest is None:
            print(f"news_sim_check: --report лише новий файл у {tempfile.gettempdir()}", file=sys.stderr)
            return 2
    ncfg.safe_stdio()
    scen = check_slots(a.cap, a.ceiling)
    check_config()
    check_feeds()
    checked = check_citation()
    report = ("# news-brief compact self-check\n\n"
              f"cap={a.cap} ceiling={a.ceiling} light={a.light}\n"
              f"scenarios={scen} citation_cases={checked}\n")
    if dest is not None:
        try:
            with open(dest, "x", encoding="utf-8") as f:
                f.write(report)
        except OSError as e:
            print(f"news_sim_check: --report не записано: {e}", file=sys.stderr)
            return 2
        print("report:", dest)
    print(f"self-check: ok (cap {a.cap}, ceiling {a.ceiling}, citation cases {checked})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
