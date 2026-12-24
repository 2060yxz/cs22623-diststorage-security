"""Key normalisation and shard placement."""
import hashlib
import os

SHARD_COUNT = 4


def normalise(key):
    """Return the platform-independent spelling of a key."""
    return os.path.normpath(key.replace("\\", "/"))


def shard_of(key, shard_count=SHARD_COUNT):
    """Return the shard that owns ``key`` (stable across processes)."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % shard_count


def is_within(base, path):
    """True when ``path`` is ``base`` itself or lives under it."""
    base_abs = os.path.abspath(base)
    path_abs = os.path.abspath(path)
    if path_abs == base_abs:
        return True
    return path_abs.startswith(base_abs + os.sep)
