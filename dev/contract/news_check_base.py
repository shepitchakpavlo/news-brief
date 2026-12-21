"""news_check_base.py — labels parity, plan() wrapper and scenario renderer (shared)."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from news_check_cfg import CAP, CEIL, CANONICAL  # noqa: E402
from news_sim_lib import I, TIER_RANK, ARTICLE_COUNT  # noqa: E402
import slots as sel  # noqa: E402
import news_fuzz_check  # noqa: E402

SECTIONS = ["Закони та рішення влади", "Політика", "Технології та AI",
            "Українське ІТ", "Світ", None]  # None = 🧪/🔁 bucket
LINE_CAP = "квота FX/безпеки поступилася: cap повністю 🔴"
LINE_FX = "квота безпеки поступилася: останній слот пішов FX"
LINE_CUT = ("квота FX/безпеки поступилася: 🔴-кластер квоти вирізано "
            "({reason})")
FOOTER_FORMULA = ("відібрано {X} з {K} кластерів (зі {Y} статей; "
                  "релевантних кластерів {Z}; відсіяно {Z_minus_X})")


def _labels():
    try:
        from pathlib import Path
        import yaml
        ex = (yaml.safe_load((Path(__file__).resolve().parent.parent / "assets"
                              / "config.example.yaml").read_text(encoding="utf-8")) or {})
        return dict(ex.get("labels") or {})
    except ImportError:  # pragma: no cover — without PyYAML the embedded uk set remains
        import prep
        return json.loads(json.dumps(prep.DEFAULTS["labels"]))


LABELS = _labels()
assert LABELS.get("footer", {}).get("formula") == FOOTER_FORMULA, LABELS
for _k, _v in (("cap_all_red", LINE_CAP), ("fx_took_last_slot", LINE_FX),
               ("quota_cluster_cut", LINE_CUT),
               ("ceiling_reason", "стеля безпеки ≤{security_ceiling}")):
    assert LABELS["footer"].get(_k) == _v, (
        "assets/config.example.yaml labels.footer.%s розійшлися з контрактом: %r != %r"
        % (_k, LABELS["footer"].get(_k), _v))
import importlib.util as _ilu  # noqa: E402

HAS_YAML = _ilu.find_spec("yaml") is not None
import prep as _prep  # noqa: E402

assert _prep.DEFAULTS.get("labels") == LABELS, "prep.DEFAULTS.labels != assets/config.example.yaml"
if HAS_YAML:
    assert _prep.DEFAULTS == _prep.defaults_from_example(), (
        "prep.DEFAULTS розійшлися з assets/config.example.yaml")

ART = ARTICLE_COUNT or len(I)          # Y футера (синтетичний набір)


def _tier(t):
    return {"red": "red", "js": "niche", "yellow": "yellow",
            "purple": "signal", "green": "green"}[t]


def _cands(order):
    """Ranked synthetic candidates for slots.select(); `quota` explicit."""
    out = []
    for i in order:
        q = []
        if I[i]["sec"]:
            q.append("security")
        if I[i]["fx"]:
            q.append("fx")
        if I[i]["tier"] == "js":
            q.append("niche")
        out.append({"id": i, "tier": _tier(I[i]["tier"]), "title": I[i]["headline"],
                    "tags": "", "quota": q})
    return out


def weakest_of(picks, order):
    """Thin wrapper over slots.weakest_of — eviction law lives in slots.py."""
    return sel.weakest_of(_cands(order), list(picks))


def plan(cap, order, ceiling=3, fx_max=2):
    """Slot Budget through scripts/slots.py — no arithmetic in the harness."""
    cfg = {"cap": cap, "security_ceiling": ceiling,
           "quotas": {"fx": {"max_slots": fx_max, "min_slots": 1},
                      "security": {"max_slots": ceiling, "min_slots": 1},
                      "niche": {"max_slots": 1, "min_slots": 0}},
           "labels": LABELS}
    cands = _cands(order)
    cnt = {"clusters": len(order), "articles": ART, "relevant": len(order)}
    try:
        r = sel.select(cands, cfg, cnt)
    except ValueError as e:
        raise AssertionError(("plan select rejected valid counts", str(e))) from None
    assert set(r.get("counts") or {}) == set(sel.QUOTA_NAMES), r.get("counts")
    _viol = news_fuzz_check.check_result(cands, cfg, cnt, r)
    assert not _viol, ("інваріант порушено в plan()", _viol, cap, ceiling, order)
    assert len(set(order)) == len(order), ("дубль у ранзі", order)
    published, evicted = r["published"], r["evicted"]
    return dict(cap=cap, reds=r["reds"], picks=r["picks"], cut=r["cut"],
                X=r["footer"]["X"], Z=r["footer"]["Z"], line=r["concession_line"],
                evicted=evicted,
                evicted_js=[i for i in evicted if I[i]["tier"] == "js"],
                js_skipped=[i for i in order if I[i]["tier"] == "js"
                            and i not in published and i not in evicted],
                free=cap - len(published), formula=r["footer"].get("formula"),
                concession=r["concession"])


from news_check_emit import emit  # noqa: E402,F401
