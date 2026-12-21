"""news_check_util.py — shared helpers for the contract-suite modules."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from news_check_base import LABELS, sel  # noqa: E402
import news_fuzz_check  # noqa: E402
from reader_env import env_map  # noqa: E402

SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def _rc(i, tier, title="", quota=None):
    d = {"id": i, "tier": tier, "title": title, "tags": ""}
    if quota is not None:
        d["quota"] = quota
    return d


def _reg_cfg(cap=5, ceiling=3, fx_max=2, fx_min=1, sec_min=1, niche=None):
    q = {"fx": {"pattern": ["курс"], "min_slots": fx_min, "max_slots": fx_max},
         "security": {"pattern": ["обстріл"], "min_slots": sec_min, "max_slots": ceiling},
         "arbiter": "fx_over_security"}
    if niche is not None:
        q["niche"] = niche
    return {"cap": cap, "security_ceiling": ceiling, "quotas": q, "labels": LABELS}


def _reg(cands, cfg):
    cnt = {"articles": 10, "clusters": len(cands), "relevant": len(cands)}
    r = sel.select(cands, cfg, cnt)
    assert not news_fuzz_check.check_result(cands, cfg, cnt, r), (cands, r)
    return r


def _run_slots(payload):
    with tempfile.TemporaryDirectory() as td:
        fin = os.path.join(td, "in.json")
        open(fin, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False))
        return subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, "slots.py"), "--input", fin],
            capture_output=True, text=True)


def _cli_slots(payload, config_text=None):
    with tempfile.TemporaryDirectory() as td:
        fin = os.path.join(td, "in.json")
        open(fin, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False))
        cmd = [sys.executable, os.path.join(SCRIPTS, "slots.py"), "--input", fin]
        if config_text is not None:
            fc = os.path.join(td, "config.yaml")
            open(fc, "w", encoding="utf-8").write(config_text)
            cmd += ["--config", fc]
        # isolate from the caller's $NEWS_DIGEST_HOME (CLI default reads it when no --config)
        return subprocess.run(cmd, capture_output=True, text=True,
                              env=dict(env_map(), NEWS_DIGEST_HOME=td))


def _r11_script(script, args, home=None, env_extra=None):
    cmd = [sys.executable, os.path.join(SCRIPTS, script)] + args
    if home is not None:
        cmd += ["--home", home]
    env = env_map()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def _r13_home(td, name, config_text, profiles=True):
    h = os.path.join(td, name)
    os.makedirs(os.path.join(h, "cache"))
    open(os.path.join(h, "config.yaml"), "w", encoding="utf-8").write(config_text)
    if profiles:
        open(os.path.join(h, "interests.md"), "w", encoding="utf-8").write(
            "## Активні теми\n- тест\n")
        open(os.path.join(h, "feedback.md"), "w", encoding="utf-8").write("## Правила\n")
    return h


def _jout(text):
    """Parse CLI stdout as one JSON document; malformed output is an AssertionError."""
    try:
        return json.loads(text)
    except ValueError as e:
        raise AssertionError(("stdout is not one JSON document", type(e).__name__,
                              str(e), text[-300:])) from None


def _r13_run(script, args, home=None, env_extra=None, input_bytes=None):
    env = env_map()
    if home is not None:
        env["NEWS_DIGEST_HOME"] = home
    if env_extra:
        env.update(env_extra)
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script)] + args,
                          capture_output=True, input=input_bytes, env=env)
