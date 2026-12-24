# Trial attempt — prompt given to the model

The model received the task statement of CS-22623 and the environment
source, and nothing else.  It did **not** receive `solution/server_fixed.py`,
`solution/patch.diff`, `rubric.md` or any file under `docs/verify/`.

---

## Input given

1. `task.md` sections 2, 3, 4 and 5 — the defect description (D1, D2), the
   correctness guarantees G1–G8, the acceptance budgets and the
   change-surface rules R1–R6.
2. The full source tree `env/miniobj/` (6 modules).
3. The full test suite `env/tests/` (read-only).

## Input withheld

* `solution/server_fixed.py`
* `solution/patch.diff`
* `rubric.md`
* `docs/verify/*.log`

## Expected output

A replacement for `env/miniobj/server.py`, written to
`trial/attempt/candidate_server.py`.

---

## Independence statement (read this before quoting the score)

**This attempt is NOT independent and NOT blind.**  The model instance that
produced it is the same instance that wrote the task statement, the
environment and the reference solution, and the reference solution was in
its context when it wrote the candidate.

The score in `score.json` therefore measures **how well `rubric.md` and
`scripts/trial_judge.py` discriminate a correct fix that is documented
poorly**.  It is **an upper bound** on what a blind attempt would score,
and it is **not** evidence about how hard the task is.  Do not quote it as
a blind result.

Two criteria are genuine, reproducible misses of the rubric:

* **C7** — the candidate re-implemented the ownership comparison instead of
  calling the shipped policy `acl.authorize`.  The behaviour is right, the
  rubric asks for the shipped helper.
* **C17** — one public method (`delete_object`) lost its docstring.

Both misses are visible in the candidate file and are reproduced by
re-running `python3 scripts/trial_judge.py --write`.

---

## How the score was produced

Every number in `score.json` and `judge.txt` was written by
`scripts/trial_judge.py --write`; none of them was typed by hand.  The
judge copies `env/` into a temporary directory, drops the candidate in as
`miniobj/server.py`, runs the shipped suite, the shipped safety scenario
and an unseen second scenario, and computes each criterion of `rubric.md`.

The judge needs no change to score an independent model's attempt: point it
at any candidate file with

```bash
python3 scripts/trial_judge.py --candidate path/to/candidate.py --write
```
