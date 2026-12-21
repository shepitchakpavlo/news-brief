"""news_check_emit.py — scenario report renderer for news_check_base."""
from __future__ import annotations

from news_check_base import I, SECTIONS, TIER_RANK, _tier


def emit(run, Y, K, title, notes):
    out = [f"### {title}", ""]
    out += [f"- {n}" for n in notes] + [""]
    out.append(f"**Слоти:** cap={run['cap']} · 🔴 {len(run['reds'])} · не-🔴 {len(run['picks'])}"
               f" · вільних після відрізів {run['free']} · вирізано 🔴 {len(run['cut'])}")
    out.append("")
    out.append("**Вибрані пункти (рівень → пункт → секція):**")
    out.append("")
    badge = {"red": "🔴", "js": "🟡+", "yellow": "🟡", "purple": "🧪/🔁", "green": "🟢"}
    pub0 = sorted(run["reds"] + run["picks"],
                  key=lambda i: (TIER_RANK[_tier(I[i]["tier"])],
                                 (run["reds"] + run["picks"]).index(i)))
    for n, i in enumerate(pub0, 1):
        it = I[i]
        tag = "🔁" if i == "crypto" else ("🧪" if it["tier"] == "purple" else badge[it["tier"]])
        extra = " [security]" if it["sec"] else (" [FX]" if it["fx"] else "")
        out.append(f"{n}. {tag} {it['headline']} — *{it['section'] or '🧪/🔁'}*{extra}")
    if run["cut"]:
        out += ["", "**Вирізані (не повертаються refill-ом):** " +
                "; ".join(f"{'🔴'}{'[sec]' if I[i]['sec'] else ''}{'[FX]' if I[i]['fx'] else ''} "
                          f"{I[i]['headline']}" for i in run["cut"])]
    if run["evicted_js"]:
        out += ["", "**Вибито квотою FX (quota-vs-quota: 🟡+ niche поступилася):** " +
                "; ".join(I[i]["headline"] for i in run["evicted_js"])]
    if run["js_skipped"]:
        out += ["", f"**JS не вліз у слоти (вільних слотів {run['free']}):** " +
                "; ".join(I[i]["headline"] for i in run["js_skipped"])]
    out += ["", "**Текст дайджесту:**", "", "```markdown", "**Дайджест новин · 2026-11-16**", ""]
    order_pub = run["reds"] + run["picks"]
    for sec in SECTIONS:
        items = [i for i in order_pub if (I[i]["section"] or None) == sec]
        if not items:
            continue
        head = {"Закони та рішення влади": "**Закони та рішення влади**",
                "Політика": "**Політика**", "Технології та AI": "**Технології та AI**",
                "Українське ІТ": "**Українське ІТ**", "Світ": "**Світ**",
                None: "**🧪 Поза профілем / 🔁 Ре-перевірка**"}[sec]
        out.append(head)
        for i in items:
            it = I[i]
            tag = "🔁" if i == "crypto" else ("🧪" if it["tier"] == "purple" else badge[it["tier"]])
            out.append(f"- {tag} **{it['headline']}** — **Факт:** {it['fact']}")
            out.append(f"  ⏱ {it['date']} · 🔗 [{it['source']}]({it['url']})")
            out.append(f"  **І що тепер?** {it['so_what']}")
        out.append("")
    out.append(f"_відібрано {run['X']} з {K} кластерів (зі {Y} статей; релевантних кластерів {run['Z']}; "
               f"відсіяно {run['Z'] - run['X']})_")
    if run["line"]:
        out.append(run["line"])
    out += ["```", "", f"**Футер (рядок 1):** `відібрано {run['X']} з {K} кластерів (зі {Y} статей; "
            f"релевантних кластерів {run['Z']}; відсіяно {run['Z'] - run['X']})`",
            f"**Футер (рядок 2, Output Format):** `{run['line']}`" if run["line"] else
            "**Футер (рядок 2, Output Format):** немає — жодна квота не поступилася", ""]
    assert run["X"] <= run["Z"] <= K <= Y, (run["X"], run["Z"], K, Y)
    return out
