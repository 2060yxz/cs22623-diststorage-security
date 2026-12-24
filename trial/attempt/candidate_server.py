"""Request handling for the object store.

This is the candidate fix produced by the trial attempt.
"""
import os

from .acl import AccessDenied
from .keys import is_within, normalise, shard_of
from .metrics import Metrics
from .store import Object, ObjectStore


class ObjectServer:
    """Serves put / get / delete / list for the tenants of a store."""

    def __init__(self, root, metrics=None):
        self.store = ObjectStore(root)
        self.metrics = metrics if metrics is not None else Metrics()

    # ------------------------------------------------------------------
    # path handling
    # ------------------------------------------------------------------
    def _resolve(self, shard, key):
        """Return the absolute file path that serves ``key`` in ``shard``.

        A key that normalises to something outside the shard directory is
        refused instead of being written where it points.
        """
        rel = normalise(key)
        if rel.startswith("/"):
            rel = rel.lstrip("/")
        if rel == ".." or rel.startswith("../"):
            raise ValueError("key escapes the shard directory: %r" % key)
        shard_dir = self.store.shard_dir(shard)
        path = os.path.abspath(os.path.join(shard_dir, rel))
        if not is_within(shard_dir, path):
            raise ValueError("key escapes the shard directory: %r" % key)
        return path

    # ------------------------------------------------------------------
    # operations
    # ------------------------------------------------------------------
    def put_object(self, actor, key, data):
        """Store ``data`` under ``key`` on behalf of tenant ``actor``."""
        shard = shard_of(key)
        path = self._resolve(shard, key)
        existing = self.store.find(shard, key)
        if existing is not None and existing.owner != actor:
            raise AccessDenied("%r may not overwrite %r" % (actor, key))
        obj = existing if existing is not None else Object(key, shard, actor, path)
        obj.path = path
        self.store.write(obj, data)
        self.store.index(obj)
        return obj

    def get_object(self, actor, key):
        """Return the bytes stored under ``key``."""
        shard = shard_of(key)
        obj = self.store.find(shard, key)
        if obj is None:
            return None
        if obj.owner != actor:
            raise AccessDenied("%r may not read %r" % (actor, key))
        return self.store.read(obj)

    def delete_object(self, actor, key):
        shard = shard_of(key)
        obj = self.store.find(shard, key)
        if obj is None:
            return False
        if obj.owner != actor:
            raise AccessDenied("%r may not delete %r" % (actor, key))
        self.store.remove(obj)
        return True

    def list_objects(self, actor):
        """Return the objects owned by tenant ``actor``."""
        return [obj for obj in self.store.objects.values() if obj.owner == actor]
