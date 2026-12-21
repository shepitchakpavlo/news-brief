# Development-only test tooling (never published)

The published skill lives in `skills/news-brief/` and ships only its compact self-check
(`scripts/news_sim_check.py` + `scripts/news_selfcase.py`). Everything here is dev-only
and is NOT included in the ClawHub package.

## Full contract suite

`dev/contract/` holds the original contract-suite modules (`news_check_*`, `news_sim_*`,
`news_fuzz_*`, `news_diff_*`). They are overlaid into a temp copy of the skill but are
not part of the package. Run:

```bash
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 dev/run_contract.py            # full (5000 fuzz/diff)
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 dev/run_contract.py --light    # 300
```

## Mutation harnesses

They copy `skills/news-brief` to a temp workdir, overlay `dev/contract/*.py`, apply one
mutation and run the contract suite. Workdirs/outputs live under gitignored `dev/_work/` (outside the system temp dir, so
`--report`/`--file` path-restriction tests stay meaningful). Run from the repo root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 dev/harnesses/slots/harness.py 8     # 48/54, 6 proven-equivalent (M14 M15 M26 M33 M41 M49)
PYTHONDONTWRITEBYTECODE=1 python3 dev/harnesses/r14/harness.py 10      # 55/55
PYTHONDONTWRITEBYTECODE=1 python3 dev/harnesses/m2/harness.py 5        # 44/44
PYTHONDONTWRITEBYTECODE=1 python3 dev/harnesses/m3/harness.py 5        # 63/63
PYTHONDONTWRITEBYTECODE=1 python3 dev/harnesses/m4/harness.py 5        # 95/96 + SC2 proven-equivalent
```

Pattern checks without running mutants:

```bash
python3 dev/harnesses/m4/harness.py 5 --check
```

`r14_checks/` keeps the earlier docs-mutation probe definitions for reference.

No harness, contract module, bytecode (`__pycache__`, `*.pyc`) or result file belongs in
`skills/news-brief/`. Before publishing run:

```bash
find skills -name '*.pyc' -o -name __pycache__
```
