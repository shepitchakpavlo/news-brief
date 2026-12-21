"""news_check_date.py — --date validation for prep/finish (path/suffix/impossible date)."""
from __future__ import annotations

import os
import tempfile

from news_check_base import HAS_YAML
from news_check_util import _r11_script

with tempfile.TemporaryDirectory() as _r11_td:
    # prep --date validated; path/impossible date → exit 2; valid date writes input
    _r11_h = os.path.join(_r11_td, "prep_home")
    os.makedirs(os.path.join(_r11_h, "cache"))
    open(os.path.join(_r11_h, "config.yaml"), "w", encoding="utf-8").write(
        "version: 1\nsources:\n  adapter: none\n")
    for _r11_day in ("2026-12-20/../x", "2026-99-99", "20261220", "2026-1-2"):
        _r11_r = _r11_script("prep.py", ["--no-scan", "--date", _r11_day], home=_r11_h)
        assert _r11_r.returncode == 2 and "Traceback" not in _r11_r.stderr, (
            _r11_day, _r11_r.returncode, _r11_r.stderr)
    assert not os.listdir(os.path.join(_r11_h, "cache")) and not os.path.exists(
        os.path.join(_r11_td, "x"))
    if HAS_YAML:      # config.yaml is read only through PyYAML (else defaults adapter blogwatcher)
        _r11_good = _r11_script("prep.py", ["--no-scan", "--date", "2026-01-02"], home=_r11_h)
        assert _r11_good.returncode == 0, _r11_good.stderr
        assert os.path.exists(os.path.join(_r11_h, "cache", "input_2026-01-02.json"))
        # existing same-day input is never overwritten → exit 2
        _r11_dup = _r11_script("prep.py", ["--no-scan", "--date", "2026-01-02"], home=_r11_h)
        assert _r11_dup.returncode == 2 and "уже існує" in _r11_dup.stderr, (
            _r11_dup.returncode, _r11_dup.stderr)
        # OSError writing the input → exit 2 without traceback
        _r11_ro = os.path.join(_r11_td, "prep_ro")
        os.makedirs(os.path.join(_r11_ro, "cache"))
        open(os.path.join(_r11_ro, "config.yaml"), "w", encoding="utf-8").write(
            "version: 1\nsources:\n  adapter: none\n")
        _r11_cd = os.path.join(_r11_ro, "cache")
        os.chmod(_r11_cd, 0o500)
        try:
            _r11_ro_r = _r11_script("prep.py", ["--no-scan", "--date", "2026-01-03"],
                                    home=_r11_ro)
        finally:
            os.chmod(_r11_cd, 0o700)
        assert _r11_ro_r.returncode == 2 and "Traceback" not in _r11_ro_r.stderr, (
            _r11_ro_r.returncode, _r11_ro_r.stderr)

    # finish --date validated (path outside cache impossible) → exit 2
    _r11_fh = os.path.join(_r11_td, "fin_home")
    os.makedirs(os.path.join(_r11_fh, "cache"))
    open(os.path.join(_r11_fh, "config.yaml"), "w", encoding="utf-8").write(
        "version: 1\nsources:\n  adapter: none\n")
    _r11_md = os.path.join(_r11_td, "digest.md")
    open(_r11_md, "w", encoding="utf-8").write("- item\n")
    for _r11_day in ("../../evil", "2026-99-99", "2026-12-20/../x", "20261220"):
        _r11_r = _r11_script("finish.py", ["--file", _r11_md, "--date", _r11_day], home=_r11_fh)
        assert _r11_r.returncode == 2 and "Traceback" not in _r11_r.stderr, (
            _r11_day, _r11_r.returncode, _r11_r.stderr)
    assert not os.listdir(os.path.join(_r11_fh, "cache"))
    assert not os.path.exists(os.path.join(_r11_td, "evil.md"))
    _r11_fgood = _r11_script("finish.py", ["--file", _r11_md, "--date", "2026-01-02"],
                             home=_r11_fh)
    assert _r11_fgood.returncode == 0, _r11_fgood.stderr
    assert os.path.exists(os.path.join(_r11_fh, "cache", "2026-01-02.md"))
