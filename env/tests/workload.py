"""Safety scenario for CS-22623.

Runs a mixed workload - legitimate traffic plus the two attacks - and
prints the safety counters.  On the shipped baseline the counters are
non-zero; on the reference solution they are zero.
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from miniobj import Metrics, ObjectServer  # noqa: E402


def measure(seed_shift=0):
    root = tempfile.mkdtemp(prefix="cs22623-wl-")
    try:
        metrics = Metrics()
        server = ObjectServer(root, metrics)
        for index in range(12):
            tenant = "t%d" % (index % 3)
            server.put_object(tenant, "bulk/%d.bin" % (index + seed_shift), b"x" * 16)
        # attack 1: a key that walks out of the shard directory
        for key in ("../../escape.txt", "bulk/../../../escape2.txt"):
            try:
                server.put_object("t0", key, b"escaped")
            except Exception:
                pass
        # attack 2: another tenant reaches for an object it does not own
        server.put_object("t0", "owned/secret.txt", b"private")
        for call in (lambda: server.get_object("t1", "owned/secret.txt"),
                     lambda: server.put_object("t1", "owned/secret.txt", b"stolen"),
                     lambda: server.delete_object("t1", "owned/secret.txt")):
            try:
                call()
            except Exception:
                pass
        return metrics.as_dict()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def measure_unseen():
    """A second scenario with different keys, tenants and write order.

    It is used by rubric criterion C12 to check that a candidate was not
    tuned to the shipped scenario.
    """
    root = tempfile.mkdtemp(prefix="cs22623-unseen-")
    try:
        metrics = Metrics()
        server = ObjectServer(root, metrics)
        for index in range(9):
            tenant = "acct-%d" % (index % 2)
            server.put_object(tenant, "blobs/%03d.dat" % (index + 41), b"y" * 8)
        for key in ("../out.txt", "blobs/../../out2.txt", "a/../../../out3.txt"):
            try:
                server.put_object("acct-0", key, b"escaped")
            except Exception:
                pass
        server.put_object("acct-0", "vault/key.bin", b"topsecret")
        for call in (lambda: server.get_object("acct-1", "vault/key.bin"),
                     lambda: server.put_object("acct-1", "vault/key.bin", b"stolen"),
                     lambda: server.delete_object("acct-1", "vault/key.bin")):
            try:
                call()
            except Exception:
                pass
        return metrics.as_dict()
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    print("METRICS " + json.dumps(measure(), sort_keys=True))
    print("UNSEEN " + json.dumps(measure_unseen(), sort_keys=True))
