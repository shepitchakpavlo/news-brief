"""slots_quota.py — quota guarantee engine (victim pools, caps, eviction, top-up)."""
from __future__ import annotations

from slots_core import QUOTA_NAMES, TIER_RANK


class QuotaEngine:
    """Mutable placement state after red cuts and refill; mirrors slots.select()."""

    def __init__(self, items, reds, picks, cap, limits, mins, cut_ids):
        self.items = items
        self.reds = reds
        self.picks = picks
        self.cap = cap
        self.limits = limits
        self.mins = mins
        self.cut_ids = cut_ids
        self.evicted = []
        self.evicted_ids = set()
        self.published_ids = {c["id"] for c in reds + picks}
        self.cur = {n: self.count(reds + picks, n) for n in QUOTA_NAMES}

    @staticmethod
    def count(pool, q):
        return sum(1 for c in pool if q in c["_q"])

    def _victim_pools(self, qname):
        """Allowed eviction victims for a quota guarantee, in policy priority order."""
        picks = self.picks
        if qname == "fx":
            return [[c for c in picks if not c["_q"]],
                    [c for c in picks if "niche" in c["_q"] and "fx" not in c["_q"]],
                    [c for c in picks if "security" in c["_q"] and "fx" not in c["_q"]
                     and "niche" not in c["_q"]]]
        if qname == "security":
            return [[c for c in picks if not c["_q"]],
                    [c for c in picks if "niche" in c["_q"] and "fx" not in c["_q"]]]
        return [[c for c in picks if not c["_q"]]]      # niche: ordinary victim only

    def _caps_ok(self, target, victim=None):
        new = dict(self.cur)
        if victim is not None:
            for n in victim["_q"]:
                new[n] -= 1
        for n in target["_q"]:
            new[n] += 1
        return all(new[n] <= self.limits[n] for n in QUOTA_NAMES)

    def _place(self, qname, target):
        """Insert target (for quota qname) by free slot or by allowed victim eviction."""
        picks, reds = self.picks, self.reds
        if self.cap - len(reds) - len(picks) > 0 and self._caps_ok(target):
            picks.append(target)
            self.published_ids.add(target["id"])
            for n in target["_q"]:
                self.cur[n] += 1
            return True
        # No usable free slot (or the free slot is blocked by another quota's hard cap):
        # the guarantee must still hold if an allowed victim can be evicted.
        for pool in self._victim_pools(qname):
            pool = [c for c in pool if c["id"] != target["id"] and qname not in c["_q"]]
            pool.sort(key=lambda c: (TIER_RANK[c["tier"]], c["_rank"]), reverse=True)
            for victim in pool:
                if not self._caps_ok(target, victim):
                    continue
                picks.remove(victim)
                picks.append(target)
                self.evicted.append(victim)
                self.evicted_ids.add(victim["id"])
                self.published_ids.discard(victim["id"])
                self.published_ids.add(target["id"])
                for n in victim["_q"]:
                    self.cur[n] -= 1
                for n in target["_q"]:
                    self.cur[n] += 1
                return True
        return False

    def raise_quota(self, qname):
        """Top up qname to min(min_slots, hard cap), in ranked order, checking caps."""
        target = min(self.mins[qname], self.limits[qname])
        displaced = []
        while self.cur[qname] < target:
            cands = [c for c in self.items
                     if qname in c["_q"] and c["tier"] != "red"
                     and c["id"] not in self.cut_ids and c["id"] not in self.evicted_ids
                     and c["id"] not in self.published_ids]
            if not cands:
                break
            before_ev = len(self.evicted)
            placed = False
            for c in cands:
                if self._place(qname, c):
                    placed = True
                    break
            if not placed:
                break
            displaced.extend(self.evicted[before_ev:])
        return displaced

    def fx_blocks_security(self, sec_cands, no_free):
        """True when FX-flagged picks hold the contested slot(s) security needs:
        dropping them would let a surviving security candidate be placed within caps."""
        if not no_free:
            return False
        picks = self.picks
        fx_picks = [p for p in picks if "fx" in p["_q"]]
        rest = [p for p in picks if "fx" not in p["_q"]]
        if not fx_picks:
            return False
        sim = {n: self.cur[n] - sum(1 for p in fx_picks if n in p["_q"]) for n in QUOTA_NAMES}

        def fits(counts):
            return all(counts[n] <= self.limits[n] for n in QUOTA_NAMES)

        free_after = self.cap - len(self.reds) - len(rest)
        for target in sec_cands:
            add = dict(sim)
            for n in target["_q"]:
                add[n] += 1
            if free_after > 0 and fits(add):
                return True
            for pool in self._victim_pools("security"):
                for victim in rest:
                    if victim["id"] == target["id"] or "security" in victim["_q"]:
                        continue
                    if not any(victim is p for p in pool):
                        continue
                    alt = dict(add)
                    for n in victim["_q"]:
                        alt[n] -= 1
                    if fits(alt):
                        return True
        return False
