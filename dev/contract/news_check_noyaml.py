"""news_check_noyaml.py — PyYAML required: every script exits 2 naming yaml + interpreter."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

from news_check_base import HAS_YAML
from news_check_util import SCRIPTS, _r13_home, _r13_run, _r11_script, _cli_slots

# R11-5: without PyYAML — slots --config clean exit 2; embedded defaults complete
with tempfile.TemporaryDirectory() as _r11_td:
    _r11_inp = os.path.join(_r11_td, "slots_in.json")
    open(_r11_inp, "w", encoding="utf-8").write(
        json.dumps({"candidates": [{"id": "a", "tier": "yellow", "title": "інше"}]}))
    _r11_cy = os.path.join(_r11_td, "c.yaml")
    open(_r11_cy, "w", encoding="utf-8").write("version: 1\ncap: 3\n")
    _r11_nc = ("import sys; sys.modules['yaml'] = None; sys.path.insert(0, %r);"
               "import slots; raise SystemExit(slots.main(['--input', %r, '--config', %r]))"
               % (SCRIPTS, _r11_inp, _r11_cy))
    _r11_r = subprocess.run([sys.executable, "-c", _r11_nc], capture_output=True, text=True)
    assert _r11_r.returncode == 2 and "Traceback" not in _r11_r.stderr, (
        _r11_r.returncode, _r11_r.stderr)
    # R15: missing PyYAML is fatal and names the module + the exact interpreter
    assert "PyYAML" in _r11_r.stderr and "yaml" in _r11_r.stderr, _r11_r.stderr
    assert sys.executable in _r11_r.stderr, (_r11_r.stderr, sys.executable)
    from reader_env import env_map
    _r11_nc0 = ("import sys; sys.modules['yaml'] = None; sys.path.insert(0, %r);"
                "import slots; raise SystemExit(slots.main(['--input', %r]))"
                % (SCRIPTS, _r11_inp))
    _r11_r = subprocess.run([sys.executable, "-c", _r11_nc0], capture_output=True, text=True,
                            env=dict(env_map(), NEWS_DIGEST_HOME=_r11_td))
    assert _r11_r.returncode == 0, _r11_r.stderr
    assert json.loads(_r11_r.stdout)["footer"].get("formula"), _r11_r.stdout
    _r11_ncd = ("import sys, json; sys.modules['yaml'] = None; sys.path.insert(0, %r);"
                "import prep; cfg = prep.defaults_from_example();"
                "print(json.dumps({'valid': prep.validate(cfg), 'labels': sorted(cfg.get('labels') or {}),"
                "'formula': ((cfg.get('labels') or {}).get('footer') or {}).get('formula')}))"
                % SCRIPTS)
    _r11_r = subprocess.run([sys.executable, "-c", _r11_ncd], capture_output=True, text=True)
    assert _r11_r.returncode == 0, _r11_r.stderr
    _r11_j = json.loads(_r11_r.stdout)
    f = __import__("news_check_base").FOOTER_FORMULA
    assert _r11_j["valid"] == [] and _r11_j["formula"] == f, _r11_j
    assert set(_r11_j["labels"]) == {"no_items", "fact", "so_what", "source", "unverified",
                                     "sections", "footer"}, _r11_j

# R15-2: missing PyYAML → every script exits 2, names module `yaml` and sys.executable
with tempfile.TemporaryDirectory() as _td:
    _h = _r13_home(_td, "noyaml", "version: 1\nsources:\n  adapter: none\n")
    _in_noyaml = os.path.join(_td, "in_noyaml.json")
    open(_in_noyaml, "w", encoding="utf-8").write(json.dumps({"candidates": []}))
    for _mod, _args in (("prep", ["--no-scan", "--print-config"]),
                        ("slots", ["--input", _in_noyaml]),
                        ("finish", ["--print-config"]),
                        ("feeds", ["list"])):
        if _mod == "feeds":   # feeds.main() takes argv too; call it directly
            _call = "import feeds as _m; raise SystemExit(_m.main(%r))" % (_args,)
        else:
            _call = "import %s as _m; raise SystemExit(_m.main(%r))" % (_mod, _args)
        _code = ("import sys; sys.modules['yaml'] = None; sys.path.insert(0, %r); "
                 % SCRIPTS) + _call
        _r = subprocess.run([sys.executable, "-c", _code], capture_output=True, text=True,
                            env=dict(__import__("reader_env").env_map(), NEWS_DIGEST_HOME=_h))
        assert _r.returncode == 2 and "Traceback" not in _r.stderr, (
            _mod, _r.returncode, _r.stderr[-400:])
        assert "PyYAML" in _r.stderr and "yaml" in _r.stderr, (_mod, _r.stderr[-400:])
        assert sys.executable in _r.stderr, (_mod, sys.executable, _r.stderr[-400:])
    assert not os.listdir(os.path.join(_h, "cache")), os.listdir(os.path.join(_h, "cache"))
