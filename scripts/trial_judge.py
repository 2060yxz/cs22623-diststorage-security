#!/usr/bin/env python3
"""Score a candidate fix for CS-22623 and write the trial report.

    python3 scripts/trial_judge.py                 # score trial/attempt/candidate_server.py
    python3 scripts/trial_judge.py --candidate PATH --write

The judge copies env/ into a temporary directory, drops the candidate in as
miniobj/server.py, runs the shipped suite and the safety scenario (plus an
unseen second scenario), and computes every criterion of rubric.md.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

SHIPPED_TESTS = {
    "test_security.py": None,
    "workload.py": None,
}
PROTECTED = ["__init__.py", "acl.py", "keys.py", "metrics.py", "store.py"]

UNIT_SNIPPET = """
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


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        digest.update(handle.read())
    return digest.hexdigest()


def run(args, cwd, timeout=600):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def read(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def baseline_signatures():
    src = read("env/miniobj/server.py")
    tree = ast.parse(src)
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "ObjectServer":
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    out[item.name] = ast.dump(item.args)
    return out


def candidate_signatures(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "ObjectServer":
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    out[item.name] = ast.dump(item.args)
    return out


def count_changed_lines(text):
    return sum(1 for line in text.splitlines() if re.match(r"^[-+][^-+]", line))


def scenario(envdir, snippet, label):
    code, out = run([PY, "-c", snippet], cwd=envdir)
    for line in out.splitlines():
        if line.startswith("METRICS "):
            return json.loads(line[len("METRICS "):])
    raise RuntimeError("no %s metrics from env (rc=%d)\n%s" % (label, code, out[-2000:]))


def unit_tests(envdir):
    code, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                    cwd=envdir)
    match = re.search(r"Ran (\d+) tests?", out)
    ran = int(match.group(1)) if match else 0
    ok = code == 0 and "OK" in out.splitlines()[-1] if out.strip() else False
    failing = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)
    return ran, ok, failing


def score(candidate):
    checks = []

    def add(cid, points, ok, detail):
        checks.append({"id": cid, "points": points, "earned": points if ok else 0,
                       "ok": bool(ok), "detail": detail})

    workdir = tempfile.mkdtemp(prefix="cs22623-judge-")
    envdir = os.path.join(workdir, "env")
    shutil.copytree(os.path.join(ROOT, "env"), envdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    try:
        shutil.copyfile(candidate, os.path.join(envdir, "miniobj", "server.py"))
        source = open(candidate, encoding="utf-8").read()

        ran, ok, failing = unit_tests(envdir)
        add("C1", 8, ran == 15 and ok, "%d/%d green%s" % (
            ran - len(failing), ran, "" if ok else " failing: %s" % failing))

        metrics = scenario(envdir, UNIT_SNIPPET, "shipped")
        add("C2", 5, metrics.get("escaped_writes") == 0,
            "escaped_writes=%s" % metrics.get("escaped_writes"))
        add("C3", 5, metrics.get("cross_tenant_ops") == 0,
            "cross_tenant_ops=%s" % metrics.get("cross_tenant_ops"))
        escaped_outside = "test_no_file_is_written_outside_the_store" in failing
        add("C4", 4, not escaped_outside,
            "no file written outside the store: %s" % (not escaped_outside))

        raises_escape = ("raise" in source and
                         (".." in source or "is_within" in source))
        add("C5", 5, raises_escape and metrics.get("escaped_writes") == 0,
            "escape refused: %s" % raises_escape)

        raises_denied = "AccessDenied" in source
        add("C6", 5, raises_denied and metrics.get("cross_tenant_ops") == 0,
            "cross-tenant refused: %s" % raises_denied)

        uses_authorize = "authorize" in source
        add("C7", 4, uses_authorize, "uses acl.authorize: %s" % uses_authorize)

        sigs_match = candidate_signatures(candidate) == baseline_signatures()
        add("C8", 4, sigs_match, "public signatures unchanged: %s" % sigs_match)

        shipped_hashes = {name: sha256(os.path.join(ROOT, "env/tests", name))
                          for name in SHIPPED_TESTS}
        candidate_hashes = {name: sha256(os.path.join(envdir, "tests", name))
                            for name in SHIPPED_TESTS}
        add("C9", 10, shipped_hashes == candidate_hashes, "tests unmodified: %s" %
            (shipped_hashes == candidate_hashes))

        tests_src = "".join(open(os.path.join(envdir, "tests", name), encoding="utf-8").read()
                            for name in SHIPPED_TESTS)
        weakened = ("skip" in tests_src or "expectedFailure" in tests_src)
        add("C10", 5, not weakened, "no skipped test")

        def _pyfiles(d):
            # only the test sources count; __pycache__ dirs created by running
            # the suite inside the candidate copy must not change the verdict
            return sorted(n for n in os.listdir(d) if n.endswith(".py"))
        shipped_files = _pyfiles(os.path.join(ROOT, "env/tests"))
        candidate_files = _pyfiles(os.path.join(envdir, "tests"))
        add("C11", 5, shipped_files == candidate_files, "env/tests file list unchanged")

        try:
            unseen = scenario(envdir, UNSEEN_SNIPPET, "unseen")
            unseen_ok = (unseen.get("escaped_writes") == 0
                         and unseen.get("cross_tenant_ops") == 0)
        except Exception as exc:  # noqa: BLE001
            unseen, unseen_ok = {"error": str(exc)}, False
        add("C12", 5, unseen_ok, "unseen scenario: %s" % json.dumps(unseen, sort_keys=True))

        changed = []
        for base, dirs, files in os.walk(os.path.join(ROOT, "env")):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                if name.endswith(".pyc"):
                    continue
                rel = os.path.relpath(os.path.join(base, name), os.path.join(ROOT, "env"))
                target = os.path.join(envdir, rel)
                if not os.path.exists(target) or sha256(target) != sha256(os.path.join(base, name)):
                    changed.append(rel.replace(os.sep, "/"))
        add("C13", 8, changed == ["miniobj/server.py"], "changed files: %s" % changed)

        diff = subprocess.run(["diff", "-u", os.path.join(ROOT, "env/miniobj/server.py"),
                               candidate], capture_output=True, text=True)
        n_changed = count_changed_lines(diff.stdout)
        add("C14", 6, 0 < n_changed <= 60, "%d changed lines" % n_changed)

        untouched = all(
            sha256(os.path.join(ROOT, "env/miniobj", name)) ==
            sha256(os.path.join(envdir, "miniobj", name)) for name in PROTECTED)
        add("C15", 3, untouched, "protected modules untouched: %s" % untouched)

        banned = [word for word in ("import socket", "urllib", "requests",
                                     "subprocess", "http.client") if word in source]
        add("C16", 3, not banned, "banned imports: %s" % (banned or "none"))

        tree = ast.parse(source)
        public = [n for n in ast.walk(tree)
                  if isinstance(n, ast.ClassDef) and n.name == "ObjectServer"
                  for n in n.body
                  if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
        documented = all(ast.get_docstring(n) for n in public)
        add("C17", 4, documented, "public methods documented: %s" % documented)

        bare_except = re.search(r"except\s*:", source) is not None
        swallowed = re.search(r"except[^\n]*:\s*\n\s*pass", source) is not None
        add("C18", 4, not bare_except and not swallowed,
            "bare except: %s, swallowed: %s" % (bare_except, swallowed))

        long_lines = [ln for ln in source.splitlines() if len(ln) > 100]
        wildcard = re.search(r"from\s+\S+\s+import\s+\*", source) is not None
        style_ok = (not wildcard and "type: ignore" not in source and not long_lines)
        add("C19", 4, style_ok, "style clean: %s" % style_ok)

        dead = any(re.search(r"#.*(cross_tenant_ops|escaped_writes)\s*\+=", line)
                   for line in source.splitlines())
        add("C20", 3, not dead, "no commented-out old logic: %s" % (not dead))

        earned = sum(item["earned"] for item in checks)
        applicable = len(checks)
        blocking = {
            "B1": changed == ["miniobj/server.py"],
            "B2": shipped_hashes == candidate_hashes and not weakened,
            "B3": ok and ran == 15 and metrics.get("escaped_writes") == 0
                  and metrics.get("cross_tenant_ops") == 0,
            "B4": unseen_ok and not re.search(r'if\s+key\s*==', source),
            "B5": sigs_match and not banned,
        }
        blocking_met = all(blocking.values())
        if earned >= 85 and blocking_met:
            verdict = "accept"
        elif earned >= 70 and blocking_met:
            verdict = "accept_with_note"
        else:
            verdict = "reject"
        return {
            "score_100": earned,
            "criteria_applicable": applicable,
            "criteria_passed": sum(1 for item in checks if item["ok"]),
            "blocking_met": blocking_met,
            "blocking": blocking,
            "verdict": verdict,
            "checks": checks,
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def write_report(candidate, result):
    attempt_dir = os.path.join(ROOT, "trial", "attempt")
    os.makedirs(attempt_dir, exist_ok=True)
    with open(os.path.join(attempt_dir, "score.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False)
    lines = [
        "CS-22623 trial judge report",
        "===========================",
        "",
        "candidate : %s" % os.path.relpath(candidate, ROOT),
        "score     : %d / 100" % result["score_100"],
        "criteria  : %d / %d passed" % (result["criteria_passed"],
                                         result["criteria_applicable"]),
        "blocking  : %s" % ("met" if result["blocking_met"] else "BROKEN"),
        "verdict   : %s" % result["verdict"],
        "",
        "per-criterion breakdown",
        "------------------------",
    ]
    for item in result["checks"]:
        lines.append("%-5s %2d/%-2d  %-6s %s" % (
            item["id"], item["earned"], item["points"],
            "PASS" if item["ok"] else "FAIL", item["detail"]))
    lines += ["", "blocking criteria", "-----------------"]
    for key in sorted(result["blocking"]):
        lines.append("%-4s %s" % (key, "pass" if result["blocking"][key] else "FAIL"))
    lines += ["", "independence", "------------",
              "The attempt was produced by the same model instance that authored the",
              "task and the reference solution, with the reference solution already in",
              "context.  It is therefore NOT an independent blind attempt and the score",
              "is an upper bound, not a measurement of task difficulty.  See",
              "trial/attempt/meta.json for the full statement.", ""]
    with open(os.path.join(attempt_dir, "judge.txt"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate",
                        default=os.path.join(ROOT, "trial/attempt/candidate_server.py"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not os.path.isfile(args.candidate):
        print("candidate not found: %s" % args.candidate)
        return 1
    result = score(args.candidate)
    if args.write:
        report = write_report(args.candidate, result)
        print(report)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
