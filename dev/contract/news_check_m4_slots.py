"""news_check_m4_slots.py — round-M4 contract: digest/slots literal usage, exit codes, counts, _fmt."""
from __future__ import annotations

import json
import tempfile

import slots as sel
from news_check_util import _cli_slots, _r13_run, _rc, _reg_cfg

# G-M4-14: _fmt converts KeyError to ValueError (broken labels.footer.formula)
_cfg = _reg_cfg(cap=2, ceiling=1, fx_max=1)
_cfg["labels"] = {"footer": {"formula": "x {oops}"}}
try:
    sel.select([_rc("y1", "yellow", "інше")], _cfg,
               {"clusters": 1, "articles": 1, "relevant": 1})
except ValueError as _e:
    assert "invalid placeholder" in str(_e) or "labels.footer" in str(_e), str(_e)
except Exception as _e:
    raise AssertionError(("broken formula raised non-ValueError",
                          type(_e).__name__, str(_e))) from None
else:
    raise AssertionError("broken labels.footer.formula accepted")

# G-M4-2 + G-M4-14: slots.py usage error rc2; stdout is UTF-8 (ensure_ascii=False)
with tempfile.TemporaryDirectory() as _td:
    _r = _r13_run("slots.py", [], home=_td)
    assert _r.returncode == 2 and b"--input" in _r.stderr, (_r.returncode, _r.stderr)
_r = _cli_slots({"candidates": [{"id": "y1", "tier": "yellow", "title": "інше"}],
                 "counts": {"clusters": 1, "articles": 1, "relevant": 1}})
assert _r.returncode == 0, (_r.returncode, _r.stderr)
assert "відібрано" in _r.stdout and "\\u" not in _r.stdout, _r.stdout[:300]

# G-M4-15: digest.py usage keeps the select line label
with tempfile.TemporaryDirectory() as _td:
    _r = _r13_run("digest.py", ["bogus"], home=_td)
    assert _r.returncode == 2, (_r.returncode, _r.stderr)
    assert "digest.py select ... → published / cut / concession / footer" in \
        _r.stderr.decode("utf-8"), _r.stderr.decode("utf-8")

# SR2/SR4: valid counts ordering accepted; result counts always carry all three keys
try:
    _r = sel.select([_rc("y1", "yellow", "інше"), _rc("y2", "yellow", "інше")],
                    _reg_cfg(cap=2, ceiling=2, fx_max=2),
                    {"clusters": 2, "articles": 10, "relevant": 2})
    _r2 = sel.select([_rc("y1", "yellow", "інше")], _reg_cfg(cap=2, ceiling=2, fx_max=2),
                     {"clusters": 3, "articles": 12, "relevant": 2})
except ValueError as _e:
    raise AssertionError(("valid counts ordering rejected", str(_e))) from None
assert _r["published"] == ["y1", "y2"], _r
assert list(_r["counts"]) == ["fx", "security", "niche"], _r["counts"]
assert _r2["footer"]["Z"] == 2 and _r2["footer"]["Z_minus_X"] == 1, _r2["footer"]
