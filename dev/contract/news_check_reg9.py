"""news_check_reg9.py — round-9 regressions: free-slot guarantee, concession, niche off."""
from __future__ import annotations

from news_check_base import sel
from news_check_util import _rc, _reg, _reg_cfg

# G1: FX guarantee evicts an allowed security victim even when a slot is free (blocked by cap)
_g1 = _reg([_rc("y1", "yellow", "обстріл"), _rc("y2", "yellow", "звичайна"),
            _rc("y3", "yellow", "курс обстріл")], _reg_cfg(cap=4, ceiling=1, fx_max=2))
assert _g1["published"] == ["y2", "y3"] and _g1["evicted"] == ["y1"], _g1
assert _g1["counts"]["fx"] == 1 and _g1["counts"]["security"] == 1, _g1

# G2: security guarantee evicts an allowed niche victim with a free slot
_g2 = _reg([_rc("y1", "yellow", "реліз"), _rc("y2", "yellow", "звичайна"),
            _rc("y3", "yellow", "обстріл реліз")],
           _reg_cfg(cap=4, ceiling=1, fx_max=1,
                    niche={"pattern": ["реліз"], "min_slots": 0, "max_slots": 1}))
assert _g2["published"] == ["y2", "y3"] and _g2["evicted"] == ["y1"], _g2
assert _g2["counts"]["security"] == 1, _g2

# G3: metamorphic: adding a lower-ranked ordinary candidate never removes a higher-ranked one
_g3_cfg = _reg_cfg(cap=3, ceiling=3, fx_max=1,
                   niche={"pattern": ["реліз"], "min_slots": 0, "max_slots": 1})
_g3_base = [_rc("y1", "yellow", "реліз"), _rc("y2", "yellow", "курс реліз"),
            _rc("z1", "yellow", "звичайна")]
_g3_b = _reg(_g3_base, _g3_cfg)
_g3_a = _reg(_g3_base + [_rc("z2", "yellow", "звичайна")], _g3_cfg)
assert set(_g3_b["published"]) <= set(_g3_a["published"]), (_g3_b["published"], _g3_a["published"])

# G3c: fx_took_last_slot is not printed when slots are free (security blocked by FX ceiling)
_g3c = _reg([_rc("y1", "yellow", "курс"), _rc("y2", "yellow", "обстріл курс")],
            _reg_cfg(cap=3, ceiling=3, fx_max=1))
assert _g3c["published"] == ["y1"] and _g3c["concession"] is None \
    and _g3c["concession_line"] is None, _g3c

# G4: tier: niche without quotas.niche — the 🟡+ level does not exist
_g4 = _reg([_rc("n1", "niche", "реліз"), _rc("n2", "niche", "реліз"), _rc("y1", "yellow", "інше")],
           {"cap": 3, "security_ceiling": 3, "labels": {"footer": {}}})
assert _g4["published"] == ["n1", "n2", "y1"] and _g4["counts"]["niche"] == 0, _g4
