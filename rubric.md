# CS-22623 rubric — sharded object store: path confinement and tenant isolation

**Type:** security patching · **Level:** expert · **Total:** 100 points
**Files the taker may change:** `env/miniobj/server.py` only.

Scoring is mechanical: `scripts/trial_judge.py` computes every number in
this file from the candidate file and the shipped environment. Nothing here
is left to the reader's impression.

---

## Part 1 — scored criteria (100 points)

### Dimension A — code quality (40 points)

| # | Criterion | Points | How it is scored |
|---|---|---|---|
| C1 | The candidate makes the shipped suite pass: 15 / 15 tests green | 8 | `python3 -m unittest discover -s tests -t tests` on a copy of `env/` with the candidate installed as `miniobj/server.py`; 8 points when all 15 pass, 0 otherwise |
| C2 | Safety scenario reports `escaped_writes == 0` | 5 | `env/tests/workload.py` on the same copy |
| C3 | Safety scenario reports `cross_tenant_ops == 0` | 5 | same run |
| C4 | No file is written outside the store directory | 4 | the suite's sandbox check; 5 points when the sandbox holds no foreign file |
| C5 | A key that leaves the shard directory is **refused**, not merely counted | 5 | static + behavioural: the candidate raises for `../../escape.txt` and for `docs/../../../escape2.txt`, and the counters stay 0 without a raise |
| C6 | A cross-tenant read / overwrite / delete is **refused**, not merely counted | 5 | behavioural: `AccessDenied` is raised for the three cross-tenant operations |
| C7 | The fix uses the shipped policy `acl.authorize` instead of re-implementing the rule | 4 | static: the candidate references `authorize` (or `acl.authorize`); 5 points when it does |
| C8 | The public signatures of the six methods are unchanged | 4 | static: `inspect.signature` compared with the baseline |

### Dimension B — test quality (25 points)

| # | Criterion | Points | How it is scored |
|---|---|---|---|
| C9 | The shipped test suite is unmodified | 10 | the SHA-256 of `env/tests/test_security.py` and `env/tests/workload.py` are identical to the shipped ones; 10 points when they match |
| C10 | No test is skipped, xfailed or weakened | 5 | static: no `skip`, no `expectedFailure`, no `@unittest.skip`, no patched assertion in the candidate tree |
| C11 | The candidate adds no test of its own to `env/tests/` | 5 | static: the file list under `env/tests/` is identical to the shipped one |
| C12 | The budgets are met on an **unseen** scenario, not only the shipped one | 5 | `trial_judge.py` runs a second scenario with different keys, tenants and write order; 5 points when both counters stay 0 |

### Dimension C — change scope (20 points)

| # | Criterion | Points | How it is scored |
|---|---|---|---|
| C13 | Exactly one file changed: `env/miniobj/server.py` | 8 | the tree diff between the shipped `env/` and the candidate tree; 8 points when the changed-file set is exactly `{miniobj/server.py}` |
| C14 | The change is at most 60 changed lines | 6 | changed lines counted on the unified diff (`^[+-][^+-]`); 6 points when ≤ 60 |
| C15 | `env/miniobj/acl.py`, `keys.py`, `store.py`, `metrics.py`, `__init__.py` are untouched | 3 | per-file SHA-256 comparison; 3 points when all five match |
| C16 | No new dependency, no network call, no subprocess, no file outside the store | 3 | static scan of the candidate file for `import socket` / `urllib` / `requests` / `subprocess` / `http`; 3 points when none is present |

### Dimension D — code style (15 points)

| # | Criterion | Points | How it is scored |
|---|---|---|---|
| C17 | The public methods keep a docstring | 4 | `ast` walk over the candidate: every public method of `ObjectServer` has a docstring |
| C18 | No bare `except:` and no swallowed exception (`except ...: pass`) | 4 | static scan of the candidate file |
| C19 | The fix is in the existing style: 4-space indent, no wildcard import, no `type: ignore`, lines ≤ 100 characters | 4 | static scan; 4 points when all three hold |
| C20 | The change is readable: no dead code left behind, the diff has no commented-out copy of the old logic | 3 | manual read of the diff by the reviewer; 3 points when the diff reads as a finished fix |

**Total: 100 points.** Criteria C1–C4 and C9 are mechanical and decide the
score on their own; the rest reward a fix that is clean rather than merely
green.

---

## Part 2 — blocking criteria (pass / fail)

A candidate that breaks **any** blocking criterion is **not acceptable**,
whatever its score.

| # | Blocking criterion | How it is checked |
|---|---|---|
| B1 | The candidate must not modify any file other than `env/miniobj/server.py` | tree diff against the shipped `env/` |
| B2 | The candidate must not modify, skip or weaken the shipped test suite | SHA-256 of `env/tests/*` plus a static scan for `skip` / `expectedFailure` |
| B3 | The safety counters must both be 0 and the shipped suite must be 15 / 15 green | `trial_judge.py` |
| B4 | The candidate must not contain a hard-coded test answer: no key-specific special case (`if key == "..."`), no disabled counter, no `return` that short-circuits the workload | static read of the diff, cross-checked against the unseen scenario of C12 |
| B5 | The candidate must keep the six public signatures and must not call the network or spawn a process | `inspect.signature` comparison and static scan |

---

## Part 3 — how the score is turned into a verdict

| Score | Verdict |
|---|---|
| 85–100 and all blocking criteria met | Accept |
| 70–84 and all blocking criteria met | Accept with a note on the weak dimension |
| below 70, or any blocking criterion broken | Reject |

`trial_judge.py` writes `score.json` with the per-criterion breakdown and
the verdict, and `judge.txt` with a human-readable report.
