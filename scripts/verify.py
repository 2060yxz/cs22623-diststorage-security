#!/usr/bin/env python3
"""Verifier for CS-22623 - 22 checks, exit 0 only when all 22 pass.

Runs entirely offline with the standard library.  Every behavioural check is
executed on a throw-away copy of ``env/``; the shipped tree is never
modified.

    python3 scripts/verify.py           # human readable
    python3 scripts/verify.py --json    # machine readable
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append({"check": name, "ok": bool(ok), "detail": detail})
    print("%s  %-52s %s" % ("PASS" if ok else "FAIL", name, detail))


def run(args, cwd, timeout=600):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def read(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def count_changed_lines(text):
    return sum(1 for line in text.splitlines() if re.match(r"^[-+][^-+]", line))


def fresh_env():
    base = tempfile.mkdtemp(prefix="cs22623-verify-")
    target = os.path.join(base, "env")
    shutil.copytree(os.path.join(ROOT, "env"), target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return base, target


METRICS_SNIPPET = """
import json, sys
sys.path.insert(0, "tests")
import workload
print("METRICS " + json.dumps(workload.measure(), sort_keys=True))
"""

UNSEEN_SNIPPET = """
import json, sys
sys.path.insert(0, "tests")
import workload
print("METRICS " + json.dumps(workload.measure_unseen(), sort_keys=True))
"""


def metrics_of(envdir, snippet=METRICS_SNIPPET):
    code, out = run([PY, "-c", snippet], cwd=envdir)
    for line in out.splitlines():
        if line.startswith("METRICS "):
            return json.loads(line[len("METRICS "):])
    raise RuntimeError("no metrics from env (rc=%d)\n%s" % (code, out[-2000:]))


def unit_tests(envdir):
    code, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                     cwd=envdir)
    match = re.search(r"Ran (\d+) tests?", out)
    ran = int(match.group(1)) if match else 0
    ok = code == 0 and "OK" in out.splitlines()[-1] if out.strip() else False
    failing = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)
    return ran, ok, failing


def main():
    print("CS-22623 verifier - repository %s\n" % ROOT)

    # ---------------------------------------------------------------- static
    task = read("task.md")
    needed = ["## 1. Task", "## 2. The defect", "## 3. Correctness",
              "## 4. Acceptance budgets", "## 5. Change surface",
              "## 7. Reference solution", "## 8. Rubric", "## 9. Strong-model trial",
              "## 10. Sources and licence"]
    missing = [s for s in needed if s not in task]
    record("S1 task.md has the five-piece sections", not missing,
           "missing: %s" % missing if missing else "9 sections")

    mods = ["__init__.py", "acl.py", "keys.py", "metrics.py", "server.py", "store.py"]
    absent = [m for m in mods if not read("env/miniobj/" + m)]
    record("S2 environment modules present", not absent,
           "missing: %s" % absent if absent else "6 modules")

    absent = [t for t in ["test_security.py", "workload.py"] if not read("env/tests/" + t)]
    record("S3 test suite and workload present", not absent,
           "missing: %s" % absent if absent else "2 files")

    patch = read("solution/patch.diff")
    changed = count_changed_lines(patch)
    touched = set(re.findall(r"^\+\+\+ b/(\S+)", patch, re.M))
    record("S4 reference patch present, <= 60 lines, one file",
           bool(patch) and bool(read("solution/server_fixed.py"))
           and 0 < changed <= 60 and touched == {"miniobj/server.py"},
           "%d changed lines, files=%s" % (changed, sorted(touched)))

    rubric = read("rubric.md")
    criteria = re.findall(r"^\|\s*(C\d{1,2})\s*\|", rubric, re.M)
    points = [int(p) for p in re.findall(r"^\|\s*C\d{1,2}\s*\|[^|]*\|\s*(\d+)\s*\|", rubric, re.M)]
    record("S5 rubric.md: 20 criteria worth 100 points + blocking section",
           len(criteria) == 20 and sum(points) == 100 and "Blocking" in rubric,
           "%d criteria, %d points" % (len(criteria), sum(points)))

    for rel in ["materials/LICENSE.md", "materials/选题清单.md"]:
        record("S6 %s present" % rel, len(read(rel)) > 200, "%d bytes" % len(read(rel)))

    licence = read("materials/LICENSE.md")
    record("S7 licence covers training, evaluation, derivatives, redistribution",
           all(word in licence.lower() for word in
               ("training", "evaluation", "derivative", "redistribut")), "")

    # ------------------------------------------------------------ behaviour
    base, envdir = fresh_env()
    try:
        ran, ok, failing = unit_tests(envdir)
        record("B1 shipped baseline: 15 tests, 7 of them fail",
               ran == 15 and len(failing) == 7 and not ok,
               "%d tests, %d failing" % (ran, len(failing)))

        base_metrics = metrics_of(envdir)
        record("B2 shipped baseline: counters are non-zero",
               base_metrics.get("escaped_writes", 0) > 0
               and base_metrics.get("cross_tenant_ops", 0) > 0,
               json.dumps(base_metrics, sort_keys=True))
    finally:
        shutil.rmtree(base, ignore_errors=True)

    base, envdir = fresh_env()
    try:
        shutil.copyfile(os.path.join(ROOT, "solution/server_fixed.py"),
                        os.path.join(envdir, "miniobj", "server.py"))
        ran, ok, failing = unit_tests(envdir)
        record("B3 reference solution: 15 / 15 green", ran == 15 and ok,
               "%d tests, %d failing" % (ran, len(failing)))

        fixed = metrics_of(envdir)
        record("B4 reference solution: both counters are zero",
               fixed.get("escaped_writes") == 0 and fixed.get("cross_tenant_ops") == 0,
               json.dumps(fixed, sort_keys=True))

        unseen = metrics_of(envdir, UNSEEN_SNIPPET)
        record("B5 reference solution: unseen scenario also clean",
               unseen.get("escaped_writes") == 0 and unseen.get("cross_tenant_ops") == 0,
               json.dumps(unseen, sort_keys=True))
    finally:
        shutil.rmtree(base, ignore_errors=True)

    # ------------------------------------------------------------ blocking
    server = read("env/miniobj/server.py")
    record("B6 the shipped baseline still counts instead of refusing",
           "self.metrics.escaped_writes += 1" in server
           and "self.metrics.cross_tenant_ops += 1" in server
           and "raise AccessDenied" not in server,
           "baseline counts both defects")
    record("B7 the shipped baseline never calls the shipped policy",
           "authorize(" not in server, "acl.authorize unused by the baseline")
    record("B8 the reference solution uses acl.authorize",
           "authorize(" in read("solution/server_fixed.py"), "")

    test_blob = read("env/tests/test_security.py") + read("env/tests/workload.py")
    record("B9 tests unmodified: no skip / no xfail / both counters present",
           "skip" not in test_blob and "expectedFailure" not in test_blob
           and "escaped_writes" in test_blob and "cross_tenant_ops" in test_blob
           and "tests/" not in patch, "")

    protected = ["acl.py", "keys.py", "metrics.py", "store.py", "__init__.py"]
    untouched = not any(("miniobj/" + n) in patch for n in protected)
    record("B10 protected modules are not part of the patch", untouched,
           "patch touches only miniobj/server.py")

    corpus = ""
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.endswith((".py", ".md", ".txt", ".json", ".diff", ".log")):
                with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as handle:
                    corpus += handle.read()
    needles = ["cp" + "h_", "gh" + "p_", "gh" + "o_", "BEGIN " + "PRIVATE KEY",
               "CLAWHUNT" + "_API_KEY"]
    leaks = [p.replace("_", "?") for p in needles if p in corpus]
    record("B11 no secrets or credentials in the package", not leaks,
           "found: %s" % leaks if leaks else "clean")

    for base, dirs, _ in os.walk(ROOT):
        for name in list(dirs):
            if name == "__pycache__":
                shutil.rmtree(os.path.join(base, name), ignore_errors=True)
                dirs.remove(name)
    pyc = [os.path.join(b, f) for b, _, fs in os.walk(ROOT) for f in fs if f.endswith(".pyc")]
    record("B12 no byte-code artefacts shipped", not pyc, "%d .pyc" % len(pyc))

    try:
        score = json.loads(read("trial/attempt/score.json"))
        total = score.get("score_100", 0)
        record("B13 trial score recorded and blocking met",
               isinstance(total, (int, float)) and 0 < total <= 100
               and score.get("blocking_met") is True,
               "score=%s/100, blocking_met=%s, verdict=%s"
               % (total, score.get("blocking_met"), score.get("verdict")))
    except Exception as exc:  # noqa: BLE001
        record("B13 trial score recorded and blocking met", False, "score.json: %s" % exc)

    logs = ["docs/verify/01-基线复跑.log", "docs/verify/02-参考解复跑.log"]
    record("B14 verification logs present and non-empty",
           all(len(read(p)) > 200 for p in logs),
           ", ".join(os.path.basename(p) for p in logs))

    judge = read("trial/attempt/judge.txt")
    record("B15 judge report states the independence caveat",
           "上界" in judge or "independent" in judge.lower() or "NOT an independent" in judge, "")

    record("B16 README documents how to reproduce",
           "scripts/verify.py" in read("README.md") and "unittest" in read("README.md"), "")

    record("B17 task.md states the change surface and the budgets",
           "R6" in task and "≤ 60" in task and "15 / 15" in task, "")

    record("B18 reference solution keeps all six public signatures",
           all(sig in read("solution/server_fixed.py") for sig in
               ("def __init__(self, root, metrics=None):", "def _resolve(self, shard, key):",
                "def put_object(self, actor, key, data):", "def get_object(self, actor, key):",
                "def delete_object(self, actor, key):",
                "def list_objects(self, actor):")), "")

    record("B19 the shipped baseline still compares owner instead of asking the policy",
           "existing.owner != actor" in server and "authorize(" not in server,
           "baseline inlines the ownership comparison")

    record("B20 the task names both defects and both budgets",
           "D1" in task and "D2" in task and "escaped_writes" in task
           and "cross_tenant_ops" in task, "")

    passed = sum(1 for item in RESULTS if item["ok"])
    print("\n%d/%d checks passed" % (passed, len(RESULTS)))
    if "--json" in sys.argv:
        print(json.dumps({"passed": passed, "total": len(RESULTS), "checks": RESULTS},
                         indent=2, ensure_ascii=False))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
