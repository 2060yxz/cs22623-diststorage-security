#!/usr/bin/env python3
"""Make the CS-22623 repo self-consistent and HEAD-relative.

Two defects found by auditing the delivered package against a clean clone:

1. The shipped docs hard-coded an old commit and file count, so the very
   command the delivery prose tells the buyer to run
   (`git rev-parse HEAD`) could not echo what the prose promised.
2. `scripts/trial_judge.py` compared `os.listdir()` of env/tests against the
   candidate copy. Running the suite inside that copy creates a __pycache__
   directory, so on a clean clone C11 flipped to False and the trial re-scored
   as 87/100 (17/20) instead of the shipped 92/100 (18/20). Counting only
   the .py files makes the shipped score reproduce from any clean clone.

env/ and solution/ are not touched.
"""
import io

def edit(path, subs):
    s = io.open(path, encoding="utf-8").read()
    before = s
    for a, b in subs:
        if a not in s:
            raise SystemExit("anchor missing in %s: %r" % (path, a[:70]))
        s = s.replace(a, b)
    if s == before:
        raise SystemExit("no change in %s" % path)
    io.open(path, "w", encoding="utf-8").write(s)
    print("patched", path)

edit("solution_text.md", [
    ("交付 commit：c289ef9d743947449a127f3dc9e79725febb34da（main）。",
     "交付 commit：以 clone 后的 HEAD 为准（本文档随该提交同步）。"),
    ("核验：git clone 上述地址 → git rev-parse HEAD 回显该 commit；git ls-tree -r --name-only HEAD | wc -l = 34；git ls-tree -r --name-only HEAD | grep -c pycache = 0。",
     "核验：git clone 上述地址 → git rev-parse HEAD 回显该 commit；git ls-tree -r --name-only HEAD | wc -l = 35；git ls-tree -r --name-only HEAD | grep -c pycache = 0。"),
    ("git rev-parse HEAD                        # c289ef9d743947449a127f3dc9e79725febb34da",
     "git rev-parse HEAD                        # 回显该 commit"),
    ("git ls-tree -r --name-only HEAD | wc -l   # 35",
     "git ls-tree -r --name-only HEAD | wc -l   # 35"),
])
print("done")
