"""news-brief simulation harness (READ-ONLY: no state writes).

Implements the slot budget of this skill's SKILL.md:
  Slot Budget  slot budget, fill order, cap guard, security ceiling <=3, FX>security arbiter
  Slot Budget (refill)     refill after red cuts (cut reds never return)
  Output Format (footer) footer formula + 3 verbatim concession lines
Asserts the footer invariant X <= Z <= K <= Y and the no-return rule.
"""
import json, os, sys
from pathlib import Path

# Sample headlines: take the first available input from the data directory, no hardcoded date.
# No file — the synthetic headlines below work (no dates and no author paths).
_HOME = Path(os.environ.get("NEWS_DIGEST_HOME") or "~/.hermes/news-digest").expanduser()
_INPUTS = sorted((_HOME / "cache").glob("input_*.json")) if (_HOME / "cache").is_dir() else []
INPUT = os.environ.get("NEWS_DIGEST_INPUT") or (str(_INPUTS[-1]) if _INPUTS else "")
try:
    ART = json.load(open(INPUT, encoding="utf-8"))["articles"] if INPUT else []
except Exception:  # noqa: BLE001
    ART = []
ARTICLE_COUNT = len(ART)          # Y in the footer; 0 → the scenario takes its own estimate

TIER_RANK = {"red": 0, "js": 1, "yellow": 2, "purple": 3, "green": 4}


def build(idx, headline, fact, so_what, section, tier, sec=False, fx=False):
    x = ART[idx] if idx < len(ART) else {"published": "2026-11-16", "url": "#",
                                        "blog": "example", "title": headline}
    return dict(headline=headline, fact=fact, so_what=so_what, section=section,
                tier=tier, sec=sec, fx=fx, date=x["published"], url=x["url"],
                source=x["blog"], raw=x["title"])


# --- item library: real headlines from input_2026-11-16.json ------------------
I = {}
I["energy"] = build(165, "Combined Russian strike on energy: Dnipro, Cherkasy, Odesa region without power",
    "Repeat strikes on energy facilities left parts of Dnipro, Kamianske, Cherkasy and Odesa region "
    "without electricity; emergency blackouts were applied.",
    "Power and water drop on schedule, without warning: plan charge, generator and 2–3 days of water.",
    "Politics", "red", sec=True)
I["kerch"] = build(86, "Ukraine struck the Kerch Bridge",
    "Defence forces confirmed a strike on the Kerch Bridge; the occupiers set up an operational HQ.",
    "Peninsula logistics get harder, Russia tightens filtration measures in Crimea — a risk for relatives/travel.",
    "Politics", "red", sec=True)
I["sanctions"] = build(10, "EU adopted a sanctions package: Russian banks, “shadow fleet”, Wildberries",
    "The EU Council approved a new package: Russian banks, shadow-fleet vessels, "
    "online retail and several refineries were hit.",
    "Longer pressure on the Russian economy; for Ukrainian sole-proprietor exporters — new counterparty checks.",
    "Politics", "red", sec=True)
I["oil"] = build(197, "SBU struck a Russian oil export preparation hub",
    "A strike on a key oil preparation hub and the Ilsky refinery cuts the Russian export flow.",
    "Russian oil revenue falls — that is the war budget of the future; fuel prices in Ukraine are barely affected.",
    "Politics", "red", sec=True)
I["oleina"] = build(56, "Russians hit the Oleina plant in Dnipro",
    "A food plant in Dnipro was hit; production capacity destroyed.",
    "The local oil/food industry market gets a supply disruption and price growth in the short term.",
    "Politics", "red", sec=True)
I["border"] = build(60, "Over 10,000 men detained for attempting to cross the border illegally",
    "In 2026 over 10 thousand men were detained for attempting an illegal border crossing.",
    "Road and border-zone checks tighten: risk of a fine/administrative report for those liable for service.",
    "Laws & Government", "red")
I["airalert"] = build(218, "The “Air Alert” app restored, sign-in via Diia",
    "The app was fully restored after an outage, Diia authorization added.",
    "Alerts work again; Diia sign-in binds the device — check that your account did not drop out.",
    "Technology & AI", "red")
I["microsoft"] = build(224, "Global Microsoft outage: what happened",
    "A global Microsoft services outage occurred; some cloud and office services were unavailable.",
    "Corporate workflows and CI depend on one vendor — keep a local fallback.",
    "Technology & AI", "red")
I["openaccess"] = build(55, "Ukrtelecom and Kyivstar launch Open Access nationwide",
    "The operators launched a joint Open Access: subscribers get access to both providers' networks nationwide.",
    "Connectivity gets more resilient during blackouts — check your plan and network roaming settings.",
    "Technology & AI", "red")
I["flights"] = build(210, "US halted all flights for several hours",
    "The US government paused all flights over “extraordinary circumstances”; an equipment failure was named as the cause.",
    "If you fly via the US or with a connection — check your flight status 24 hours ahead, not 2.",
    "World", "red")
I["starlink"] = build(152, "Zelenskyy urged lifting Starlink restrictions for Ukraine",
    "The president publicly urged the US and Musk to remove geographic Starlink restrictions on Ukrainian territory.",
    "Starlink restrictions hurt connectivity at the front and in frontline communities — still an open issue.",
    "Technology & AI", "red")
I["donbas"] = build(199, "Donbas for NATO membership: what Zelenskyy said",
    "Zelenskyy described the negotiating framework on Donbas and possible NATO membership.",
    "This is the outline of a future deal — security and territorial issues are settled in one package.",
    "Politics", "red")
I["transport"] = build(238, "Zelenskyy wants free public transport in Kyiv",
    "The president spoke in favour of free public transport in Kyiv; the city hall points to the cost.",
    "For Kyiv residents — a potential cut in expenses, but the funding source is not yet defined.",
    "Politics", "red")
I["customs"] = build(44, "Customs reports growth in preferences for importers",
    "Customs recorded a growing volume of preferences granted to importers.",
    "Fewer customs payments in the budget — an argument to revisit the benefits; for importers the benefits remain.",
    "Laws & Government", "red")
I["nabu"] = build(42, "Kravchenko claimed NABU and SAP “stole documents” during searches",
    "The head of the State Customs Service said NABU and SAP “stole documents” during searches; "
    "the anti-corruption bodies rejected the claim.",
    "The conflict between customs and anti-corruption bodies complicates customs reform — and duties sit in your prices.",
    "Laws & Government", "red")
I["storm"] = build(221, "Storm Charles: floods and cancelled flights in southern Europe",
    "Storm Charles caused floods and flight cancellations in southern European countries.",
    "Cancellations and airport queues — a risk for connecting flights through the EU.",
    "World", "red")
I["trade"] = build(168, "Canada and the US report progress on a trade deal",
    "Canada and the US made progress in trade-deal negotiations.",
    "Global trade blocs are regrouping — a signal for exporters and suppliers.",
    "World", "red")
# finance bucket (FX quota) — real finance headline, no rate headlines exist in this input
I["aid8"] = build(61, "EU Council backed nearly €8bn for Ukraine",
    "The EU Council backed allocating almost €8 billion to Ukraine — the largest such tranche.",
    "The money goes to the budget: it steadies the rate and funds payouts; the terms are in the Council decision.",
    "Laws & Government", "red", fx=True)
I["credit45"] = build(77, "Brussels wants to give Ukraine a UAH 45bn loan",
    "The EU is preparing a loan to Ukraine worth 45 billion hryvnias in hryvnia equivalent.",
    "External financing supports the hryvnia rate and budget payouts — it affects your prices and salaries.",
    "Laws & Government", "yellow", fx=True)
# security, non-red (competes with FX for the last free slot in scenario A)
I["estonia"] = build(143, "Estonia closes all border checkpoints with Russia",
    "Estonia decided to close all border checkpoints with Russia after an attack on a drone maker.",
    "The Baltic border gets stricter: routes and crossing times change.",
    "Politics", "yellow", sec=True)
I["js"] = build(249, "JavaScript Weekly: how X is rewriting its web app",
    "The issue breaks down how X (Twitter) is rewriting its web client. Key point: a move to a new rendering path and "
    "lower time to interactive.",
    "For frontend — a practical case of migrating a large app without a full rewrite.",
    "Technology & AI", "js")
I["uforce"] = build(217, "UFORCE introduces options for all employees",
    "UFORCE announced an options program for all employees, not only top management.",
    "Another market signal: companies compete for people beyond salary — ask about options in your offer.",
    "Tech & Jobs", "yellow")
I["burnout"] = build(81, "38% of IT workers feel burned out",
    "In a DOU survey, 38% of IT workers reported burnout; most often where there is overwork.",
    "Burnout correlates with hours and money: review your workload before it becomes a reason to leave.",
    "Tech & Jobs", "yellow")
I["ai_base"] = build(214, "Ukraine to create a text corpus for AI training",
    "Ukraine plans to create a corpus of Ukrainian texts for training AI models.",
    "Ukrainian gets more data in models — in practice, better Ukrainian-language answers.",
    "Tech & Jobs", "yellow")
I["nvidia"] = build(208, "Huang's exit left a hole in AI startup funding",
    "After Jensen Huang's exit from Nvidia, VCs and founders speak of a funding gap for AI startups.",
    "Rounds for AI infrastructure get selective — it affects hiring and salaries in the industry.",
    "Technology & AI", "yellow")
I["langchain"] = build(212, "LangChain valued at $3bn",
    "Startup LangChain raised a new round at a $3bn valuation.",
    "AI agent frameworks consolidate around a few players — stack choice becomes a bet on a vendor.",
    "Technology & AI", "yellow")
I["pope"] = build(128, "Pope Leo demands justice for murdered Amazon defenders",
    "Pope Leo called for justice for people killed defending the Amazon.",
    "A religious heavyweight enters climate policy — a signal, not an event with direct consequences.",
    "World", "purple")
I["crypto"] = build(196, "Trump-linked companies face a $1bn debt crisis",
    "A Trump-linked company faces a debt crisis amid the bitcoin slide.",
    "Crypto exposure in political structures becomes a financial risk — outside your profile, but systemic.",
    None, "purple")  # 🔁 re-check (excluded topic: crypto)
I["starship"] = build(184, "SpaceX caught part of Starship",
    "SpaceX caught part of the Starship rocket as it returned to Earth.",
    "Reusability becomes the norm: cheaper launch — a longer horizon for space services.",
    "World", "green")
I["gemini"] = build(232, "Gemini Decisions API",
    "Google unveiled the Gemini Decisions API for managed decisions in apps.",
    "Less custom logic for agent scenarios — a candidate to replace home-grown orchestrators.",
    "Technology & AI", "green")
I["sa"] = build(57, "Two mass shootings in South Africa: 17 dead",
    "Two mass shootings occurred in South Africa; 17 people died.",
    "A wave of violence in the region — background for security decisions of businesses operating there.",
    "World", "yellow")
