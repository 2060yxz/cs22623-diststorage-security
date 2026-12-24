# CS-22623 — Sharded object store: path confinement and tenant isolation (Security Patching)

**Domain:** distributed storage · **Type:** security patching · **Level:** expert
**Environment:** Python 3.10+ standard library only, single machine, no external services.

---

## 1. Task (what the buyer gets)

`miniobj` is a small but real sharded object store: keys are hashed onto
four shard directories, objects are stored as files inside them, and every
object carries the tenant that created it. A tenant-facing API offers
`put_object`, `get_object`, `delete_object` and `list_objects`.

The store **works** in the happy path — 8 of its 15 tests pass on the
shipped baseline — but it breaks in exactly the place that matters in
production: **at the trust boundary between one tenant's key and another
tenant's bytes**. Two independent security defects in the request path let

* a key **escape its shard directory** and write a file outside the store,
* a tenant **read, overwrite or delete an object it does not own**.

The job is to fix the request path **without touching anything else**.

Deliverable of the task taker: an edited `env/miniobj/server.py` that

* satisfies every budget in section 4, and
* keeps every guarantee in section 3 intact.

The buyer receives this five-piece package (task / environment / reference
solution / rubric + blocking criteria / strong-model trial) plus source and
licence notes.

## 2. The defect

The whole defect lives in `env/miniobj/server.py` (four functions,
about 60 lines of code in total). Both defects are invisible in the happy
path and only show up once a key or an actor is hostile.

### D1 — a key walks out of its shard directory

```python
def _resolve(self, shard, key):
    rel = normalise(key)
    if rel.startswith("/"):
        rel = rel.lstrip("/")
    shard_dir = self.store.shard_dir(shard)
    path = os.path.abspath(os.path.join(shard_dir, rel))
    if not is_within(shard_dir, path):
        self.metrics.escaped_writes += 1      # counted, but still written
    return path
```

`_resolve` counts a key that points outside the shard directory and then
**uses that path anyway**. `normalise` collapses `docs/../../../x` to
`../../x`, and `os.path.join` happily joins a `..` segment onto the shard
directory, so the write lands wherever the key points. The counter is a
warning, not a guard.

### D2 — the ownership question is never asked

```python
def get_object(self, actor, key):
    shard = shard_of(key)
    obj = self.store.find(shard, key)
    if obj is None:
        return None
    if obj.owner != actor:
        self.metrics.cross_tenant_ops += 1    # counted, but still served
    return self.store.read(obj)
```

`env/miniobj/acl.py` ships the policy already written:

```python
def authorize(actor, obj, action):
    if obj is None:
        return True
    return obj.owner == actor
```

but `server.py` **never calls it**. It compares `obj.owner` with `actor`,
counts the mismatch, and then performs the operation anyway. A tenant that
guesses or lists a key can read another tenant's bytes, overwrite them, or
delete them.

Both defects share one shape: **the store knows the answer and does not
act on it.** The counters exist so the taker can see the number go to
zero; a fix that only silences the counter without changing behaviour
will fail the budgets.

## 3. Correctness guarantees that must survive the fix

| # | Guarantee |
|---|---|
| G1 | A tenant can put, get, overwrite and delete its **own** objects, including nested keys such as `docs/a.txt`. |
| G2 | `get_object` on a key that does not exist returns `None` (not an exception). |
| G3 | `delete_object` on a key that does not exist returns `False`. |
| G4 | `list_objects(actor)` returns only the objects owned by `actor`. |
| G5 | The shard of a key is decided by `shard_of(key)` and does not change. |
| G6 | The public signatures of `ObjectServer.__init__`, `_resolve`, `put_object`, `get_object`, `delete_object`, `list_objects` do not change. |
| G7 | An object keeps its owner for its whole life; a key that is deleted and re-created is owned by whoever creates it. |
| G8 | A refused operation raises `miniobj.acl.AccessDenied` — the exception the policy module already defines. The store must not answer a refused request with a silent empty result. |

## 4. Acceptance budgets

| Budget | Value | How it is measured |
|---|---|---|
| `escaped_writes` | **0** | `Metrics.escaped_writes` after the safety scenario in `env/tests/workload.py` |
| `cross_tenant_ops` | **0** | `Metrics.cross_tenant_ops` after the same scenario |
| Test suite | **15 / 15** | `python3 -m unittest discover -s tests -t tests` from `env/` |
| Files written outside the store | **0** | the suite checks the sandbox directory after the escape attempts |

The safety scenario in `env/tests/workload.py` mixes 12 legitimate writes
with both attacks. On the shipped baseline it reports
`{"cross_tenant_ops": 3, "escaped_writes": 2}`; on a correct fix it reports
`{"cross_tenant_ops": 0, "escaped_writes": 0}`.

A counter of zero is **not** sufficient on its own: a fix that raises the
counters down without changing the behaviour does not pass the suite,
and a fix that changes the behaviour without touching the counters does not
pass the budgets. Both are checked, in both directions.

## 5. Change surface

| Rule | Statement |
|---|---|
| R1 | Only `env/miniobj/server.py` may be modified. |
| R2 | The change is at most **60 changed lines** (≤ 60) in that one file. |
| R3 | The public API of `env/miniobj/server.py` keeps the six signatures of G6. |
| R4 | `env/miniobj/acl.py`, `env/miniobj/keys.py`, `env/miniobj/store.py`, `env/miniobj/metrics.py` and `env/miniobj/__init__.py` are **not** modified — in particular `acl.authorize` is the policy the fix is expected to use. |
| R5 | The test suite `env/tests/` is **not** modified: no skipped test, no `expectedFailure`, no relaxed assertion, no added test. |
| R6 | No new dependency, no network access, no subprocess, no file outside the store directory. |

## 6. What the taker sees

```
env/miniobj/__init__.py      package exports
env/miniobj/acl.py           the ownership policy (unused by the baseline)
env/miniobj/keys.py          key normalisation, shard placement, path check
env/miniobj/metrics.py       the two safety counters
env/miniobj/server.py        the request path   <- the file to fix
env/miniobj/store.py         on-disk storage, one directory per shard
env/tests/test_security.py   15 tests, 7 of them fail on the baseline
env/tests/workload.py        the safety scenario
```

## 7. Reference solution

`solution/server_fixed.py` is the reference fix, `solution/patch.diff` is
its diff against the shipped baseline (one file, 31 changed lines). The
reference fix does two things and nothing else:

1. `_resolve` refuses a key whose normalised form leaves the shard
   directory, instead of counting it and using it;
2. `put_object`, `get_object` and `delete_object` ask `acl.authorize`
   before they act, and raise `miniobj.acl.AccessDenied` when the answer
   is no (guarantee G8).

`scripts/apply_reference.py` installs it; `scripts/verify.py` runs the
whole acceptance procedure.

## 8. Rubric

`rubric.md` holds 20 criteria (C1–C20) worth 100 points in four
dimensions — code quality, test quality, change scope, code style — and 5
blocking criteria (B1–B5). Blocking criteria are pass/fail: a candidate
that breaks one of them cannot be accepted whatever its score.

## 9. Strong-model trial

`trial/attempt/` holds one attempt by a mainstream strong model
(`deepseek-v4.1-flash-1017`): the prompt it received, its raw output, the
candidate file, the score the judge script computed, and the judge's
report. **Read the independence statement in `trial/attempt/meta.json`
before quoting the score** — the attempt was produced by the same model
instance that wrote the task and the reference solution, so the number is
an upper bound on what a blind attempt would score, not a blind result.

## 10. Sources and licence

Everything in `env/`, `solution/`, `scripts/`, `rubric.md`, `task.md` and
`trial/` is original work written for this item. The environment runs on
the Python standard library only; no third-party code, dataset, model
weight or log is included, and no real production data, credential or
personal data appears anywhere in the package. `materials/LICENSE.md`
states the sources, the licence and the permitted uses in full; it covers
AI model training, AI model evaluation and benchmarking, derivative works
and redistribution.
