#!/usr/bin/env python3
"""digest.py — single entry point for the deterministic half of news-brief.

  python3 scripts/digest.py prep   [prep.py args]    # scan + unread → cache/input_<date>.json
  python3 scripts/digest.py select [slots.py args]   # ranked candidates → published/cut/concession/footer
  python3 scripts/digest.py finish [finish.py args]  # archive + per-article read by input id (after delivery)

Lifecycle (agent-owned steps in capitals): prep → select → DELIVER → finish
(archive + guarded per-id read of cited articles) → STATE (agent writes cache/state.json).
finish.py refuses stale/invalid input with exit 3 and never marks anything read without a
confirmed cited-id set; there is no bulk queue-wide read.

Exit codes are defined here once and checked against references/setup-ops.md §6 by the
contract suite (`news_sim_check.py` docs-vs-code test).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import finish  # noqa: E402
import prep  # noqa: E402
import slots  # noqa: E402

ORDER = ("prep", "select", "finish")
LIFECYCLE = ("prep", "select", "DELIVER", "finish:archive+read-by-id", "STATE:cache/state.json")
EXIT_CODES = {
    "prep": {0: "ok", 1: "db read failed", 2: "usage/config/input exists"},
    "select": {0: "ok", 2: "bad input/config"},
    "finish": {0: "archived (per-id read done or skipped with reason)",
               1: "bw missing/read failed", 2: "usage/config/empty",
               3: "stale/invalid/missing input (digest only)"},
}


def main(argv=None) -> int:
    import news_config
    news_config.safe_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ORDER:
        print("digest: підкоманда одна з " + " | ".join(ORDER) + "\n"
              "  digest.py prep ...   → cache/input_<date>.json\n"
              "  digest.py select ... → published / cut / concession / footer\n"
              "  digest.py finish ... → архів + позначення цитованих статей прочитаними\n"
              "порядок: prep → select → доставка → finish → state.json",
              file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    mod = {"prep": prep, "select": slots, "finish": finish}[cmd]
    return int(mod.main(rest) or 0)


if __name__ == "__main__":
    sys.exit(main())
