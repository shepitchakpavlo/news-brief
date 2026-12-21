"""news_defaults.py — the embedded copy of assets/config.example.yaml + constants.

Authoritative defaults are `assets/config.example.yaml`; this copy exists for a
PyYAML-less environment (the contract test asserts both are equal when PyYAML exists).
"""
from __future__ import annotations

DEFAULT_HOME = "~/.hermes/news-digest"
LEGACY_DIR = "~/.hermes"  # where interests.md/feedback.md lived before v3
LEGACY_FILES = {"interests": "news-interests.md", "feedback": "news-feedback.md"}
ADAPTERS = ("blogwatcher", "none")
ARBITERS = ("fx_over_security",)
DELIVERY_TARGETS = ("local", "origin", "bot-chat")
QUOTA_NAMES = ("fx", "security", "niche")
LABEL_KEYS = (
    "no_items", "fact", "so_what", "source", "unverified",
    "sections.out_of_profile", "sections.recheck", "sections.proposals",
    "footer.formula", "footer.cap_all_red", "footer.fx_took_last_slot",
    "footer.quota_cluster_cut", "footer.ceiling_reason",
)

DEFAULTS = {
    "version": 1,
    "language": "uk",
    "cap": 15,
    "freshness_hours": 12,
    "security_ceiling": 3,
    "sections": ["Закони та рішення влади", "Політика", "Технології та AI",
                 "Українське ІТ", "Світ"],
    "sources": {
        "adapter": "blogwatcher",
        "bw_bin": "",  # empty = `blogwatcher-cli` from PATH
        "bw_db": "~/.blogwatcher-cli/blogwatcher-cli.db",
    },
    "quotas": {
        "fx": {"pattern": ["курс", "євро", "долар", "тариф", "податок", "зарплат", "грн"],
               "min_slots": 1, "max_slots": 2},
        "security": {"pattern": ["обстріл", "удар", "безпека", "війна", "енерг"],
                     "min_slots": 1, "max_slots": 3},
        "arbiter": "fx_over_security",
    },
    "delivery": {"target": "local"},
    "labels": {
        "no_items": "немає",
        "fact": "Факт:",
        "so_what": "І що тепер?",
        "source": "Джерело",
        "unverified": "⚠️ не верифіковано",
        "sections": {
            "out_of_profile": "🧪 Поза профілем",
            "recheck": "🔁 Ре-перевірка",
            "proposals": "📌 Пропозиції по профілю",
        },
        "footer": {
            "formula": "відібрано {X} з {K} кластерів (зі {Y} статей; релевантних кластерів {Z}; відсіяно {Z_minus_X})",
            "cap_all_red": "квота FX/безпеки поступилася: cap повністю 🔴",
            "fx_took_last_slot": "квота безпеки поступилася: останній слот пішов FX",
            "quota_cluster_cut": "квота FX/безпеки поступилася: 🔴-кластер квоти вирізано ({reason})",
            "ceiling_reason": "стеля безпеки ≤{security_ceiling}",
        },
    },
    "feeds": {"auto_sync": True, "feeds": []},
}
KNOWN_TOP = set(DEFAULTS)
