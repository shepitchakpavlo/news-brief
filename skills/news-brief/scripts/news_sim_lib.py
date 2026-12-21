"""news_sim_lib.py — synthetic article set for the news-brief slot-arithmetic check."""
from __future__ import annotations

from news_sim_items1 import I as _I1
from news_sim_items2 import I as _I2
from news_sim_items3 import I as _I3
from news_sim_items4 import I as _I4
from news_sim_items_factory import build  # noqa: F401
from slots import TIER_RANK, quota_match  # noqa: F401

ARTICLE_COUNT = 0                 # Y in the footer: the synthetic set size
I = {}
for _part in (_I1, _I2, _I3, _I4):
    I.update(_part)
