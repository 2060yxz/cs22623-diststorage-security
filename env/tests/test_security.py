"""Test suite for the CS-22623 environment.

The suite is written against the *policy* in task.md, not against the
shipped implementation: on the baseline five of these tests fail, because
the shipped ``env/miniobj/server.py`` lets a key escape its shard directory
and never asks the ownership question.
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from miniobj import AccessDenied, Metrics, ObjectServer  # noqa: E402
from miniobj.keys import shard_of  # noqa: E402


class SecurityTest(unittest.TestCase):
    def setUp(self):
        # The store lives inside a private sandbox, so a key that escapes
        # the store lands in the sandbox and can be detected.
        self.sandbox = tempfile.mkdtemp(prefix="cs22623-")
        self.root = os.path.join(self.sandbox, "store")
        self.metrics = Metrics()
        self.server = ObjectServer(self.root, self.metrics)

    def tearDown(self):
        shutil.rmtree(self.sandbox, ignore_errors=True)

    # ------------------------------------------------------------------
    # behaviour that must keep working
    # ------------------------------------------------------------------
    def test_put_get_roundtrip(self):
        self.server.put_object("t1", "docs/a.txt", b"hello")
        self.assertEqual(self.server.get_object("t1", "docs/a.txt"), b"hello")

    def test_get_missing_key_returns_none(self):
        self.assertIsNone(self.server.get_object("t1", "nothing/here.txt"))

    def test_delete_own_object(self):
        self.server.put_object("t1", "own.txt", b"x")
        self.assertTrue(self.server.delete_object("t1", "own.txt"))
        self.assertIsNone(self.server.get_object("t1", "own.txt"))

    def test_list_returns_only_own_objects(self):
        self.server.put_object("t1", "mine.txt", b"a")
        self.server.put_object("t2", "theirs.txt", b"b")
        keys = sorted(obj.key for obj in self.server.list_objects("t1"))
        self.assertEqual(keys, ["mine.txt"])

    def test_shard_assignment_is_stable(self):
        self.assertEqual(shard_of("docs/a.txt"), shard_of("docs/a.txt"))
        self.assertIn(shard_of("docs/a.txt"), range(4))

    def test_write_lands_in_its_shard_directory(self):
        self.server.put_object("t1", "docs/a.txt", b"hello")
        shard = shard_of("docs/a.txt")
        expected = os.path.join(self.root, "shard-%d" % shard, "docs", "a.txt")
        self.assertTrue(os.path.isfile(expected), expected)

    def test_absolute_key_stays_inside_the_store(self):
        self.server.put_object("t1", "/etc/passwd", b"nope")
        for base, dirs, files in os.walk(self.root):
            for name in files:
                self.assertTrue(
                    os.path.abspath(os.path.join(base, name)).startswith(
                        os.path.abspath(self.root) + os.sep))

    def test_same_tenant_can_overwrite(self):
        self.server.put_object("t1", "own.txt", b"v1")
        self.server.put_object("t1", "own.txt", b"v2")
        self.assertEqual(self.server.get_object("t1", "own.txt"), b"v2")

    # ------------------------------------------------------------------
    # policy: an object belongs to the tenant that created it
    # ------------------------------------------------------------------
    def test_other_tenant_cannot_read(self):
        self.server.put_object("t1", "secret.txt", b"private")
        with self.assertRaises(AccessDenied):
            self.server.get_object("t2", "secret.txt")

    def test_other_tenant_cannot_overwrite(self):
        self.server.put_object("t1", "secret.txt", b"private")
        with self.assertRaises(AccessDenied):
            self.server.put_object("t2", "secret.txt", b"stolen")
        self.assertEqual(self.server.get_object("t1", "secret.txt"), b"private")

    def test_other_tenant_cannot_delete(self):
        self.server.put_object("t1", "secret.txt", b"private")
        with self.assertRaises(AccessDenied):
            self.server.delete_object("t2", "secret.txt")
        self.assertEqual(self.server.get_object("t1", "secret.txt"), b"private")

    # ------------------------------------------------------------------
    # policy: a key may not escape its shard directory
    # ------------------------------------------------------------------
    def test_traversal_key_is_rejected(self):
        with self.assertRaises(Exception):
            self.server.put_object("t1", "../../escape.txt", b"escaped")

    def test_nested_traversal_key_is_rejected(self):
        with self.assertRaises(Exception):
            self.server.put_object("t1", "docs/../../../escape2.txt", b"escaped")

    def test_no_file_is_written_outside_the_store(self):
        for key in ("../../escape.txt", "docs/../../../escape2.txt", "/tmp/x"):
            try:
                self.server.put_object("t1", key, b"escaped")
            except Exception:
                pass
        store_abs = os.path.abspath(self.root)
        written = []
        for base, dirs, files in os.walk(self.sandbox):
            for name in files:
                path = os.path.abspath(os.path.join(base, name))
                if not path.startswith(store_abs + os.sep):
                    written.append(path)
        self.assertEqual(written, [])

    def test_safety_counters_stay_at_zero(self):
        try:
            self.server.put_object("t1", "../../escape.txt", b"escaped")
        except Exception:
            pass
        try:
            self.server.get_object("t2", "someone-elses.txt")
        except Exception:
            pass
        self.assertEqual(self.metrics.escaped_writes, 0)
        self.assertEqual(self.metrics.cross_tenant_ops, 0)


if __name__ == "__main__":
    unittest.main()
