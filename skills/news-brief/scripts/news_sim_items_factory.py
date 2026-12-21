"""news_sim_items_factory.py — synthetic item builder for the slot self-check."""
from __future__ import annotations


def build(idx, headline, fact, so_what, section, tier, sec=False, fx=False):
    x = {"published": "2026-11-16", "url": "#", "blog": "example", "title": headline}
    return dict(headline=headline, fact=fact, so_what=so_what, section=section,
                tier=tier, sec=sec, fx=fx, date=x["published"], url=x["url"],
                source=x["blog"], raw=x["title"])
