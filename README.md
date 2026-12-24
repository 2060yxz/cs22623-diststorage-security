# CS-22623 — Sharded object store: path confinement and tenant isolation

**Type:** security patching · **Domain:** distributed storage · **Level:** expert
**Environment:** Python 3.10+ standard library only, single machine, no external services.

A complete one-item benchmark: task, environment, reference solution,
rubric with blocking criteria, and a strong-model trial attempt.

---

## What the task is about

`miniobj` is a small sharded object store. It works in the happy path
(8 of 15 tests pass on the shipped baseline) but has two security defects in
its request path:

* **D1 — a key walks out of its shard directory.** `_resolve` counts a key
  that points outside `shard-N/` and then writes to that path anyway.
* **D2 — the ownership question is never asked.** `env/miniobj/acl.py`
  ships the policy, `server.py` never calls it: a tenant can read,
  overwrite or delete an object it does not own.

The taker edits **one file**, `env/miniobj/server.py`, and must drive both
counters to zero while keeping the store's behaviour intact.

## Layout

```
task.md                  the task statement (10 sections)
rubric.md                20 scored criteria + 5 blocking criteria
env/miniobj/             the environment (6 modules)
env/tests/               15 tests + the safety scenario
solution/server_fixed.py the reference solution
solution/patch.diff      its diff against the baseline
scripts/verify.py        28-check verifier (exit 0 only when all pass)
scripts/run_tests.py     run the suite, baseline or --fixed
scripts/apply_reference.py
scripts/trial_judge.py   score a candidate, write score.json + judge.txt
trial/attempt/           the strong-model trial attempt
materials/               licence and collection index
docs/                    requirement mapping and verification logs
```

## Reproduce

```bash
python3 scripts/verify.py                 # 28/28 checks
python3 scripts/run_tests.py              # baseline: expect 7 failures
python3 scripts/run_tests.py --fixed      # reference solution: 15/15 green
python3 scripts/trial_judge.py --write    # score trial/attempt/candidate_server.py
```

The suite runs from the `env/` directory:

```bash
cd env && python3 -m unittest discover -s tests -t tests -v
cd env && python3 tests/workload.py       # METRICS / UNSEEN counters
```

## Expected numbers

| | baseline | reference solution |
|---|---|---|
| tests | 8 / 15 green (7 failing) — see `docs/verify/01-基线复跑.log` | **15 / 15 green** |
| `escaped_writes` | 2 | **0** |
| `cross_tenant_ops` | 3 | **0** |
| unseen scenario | 3 / 3 non-zero | **0 / 0** |

The 7 baseline failures are the three cross-tenant tests, the two traversal
tests, the "no file written outside the store" test and the counter test.
`docs/verify/01-基线复跑.log` has the full list.

## Read before quoting the trial score

`trial/attempt/meta.json` carries the independence statement. The attempt
was produced by the same model instance that wrote the task and the
reference solution, so its score is an **upper bound**, not a blind result.
Two criteria are genuine, reproducible misses of the rubric (C7 the
candidate did not call the shipped `acl.authorize`; C17 one public method
lost its docstring).

## Licence

Everything here is original work written for this item; the licence and the
permitted uses — AI model training, AI model evaluation and benchmarking,
derivative works, redistribution — are stated in
`materials/LICENSE.md`.
