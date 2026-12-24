"""On-disk object store: one directory per shard."""
import os


class Object:
    """One stored object."""

    def __init__(self, key, shard, owner, path):
        self.key = key
        self.shard = shard
        self.owner = owner
        self.path = path
        self.data = b""


class ObjectStore:
    """Stores objects as files under ``root/shard-N/``."""

    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self.objects = {}

    def shard_dir(self, shard):
        path = os.path.join(self.root, "shard-%d" % shard)
        os.makedirs(path, exist_ok=True)
        return path

    def find(self, shard, key):
        return self.objects.get((shard, key))

    def index(self, obj):
        self.objects[(obj.shard, obj.key)] = obj

    def write(self, obj, data):
        parent = os.path.dirname(obj.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(obj.path, "wb") as handle:
            handle.write(data)
        obj.data = data

    def read(self, obj):
        with open(obj.path, "rb") as handle:
            return handle.read()

    def remove(self, obj):
        try:
            os.remove(obj.path)
        except FileNotFoundError:
            pass
        self.objects.pop((obj.shard, obj.key), None)
