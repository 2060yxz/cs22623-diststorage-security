#!/usr/bin/env python3
"""Install the reference solution into the shipped env tree.

    python3 scripts/apply_reference.py

This rewrites env/miniobj/server.py in place.  It is meant for a manual
"show me the fixed store" step; scripts/run_tests.py and scripts/verify.py
never call it - they copy the reference into a throw-away tree instead, so
the shipped baseline stays intact.
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "solution", "server_fixed.py")
TARGET = os.path.join(ROOT, "env", "miniobj", "server.py")


def main():
    if not os.path.isfile(SOURCE):
        print("reference solution missing: %s" % SOURCE)
        return 1
    shutil.copyfile(SOURCE, TARGET)
    print("installed reference solution into env/miniobj/server.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
