"""Tenant ownership rules for the object store."""


class AccessDenied(Exception):
    """Raised when a tenant touches an object it does not own."""


def authorize(actor, obj, action):
    """Return True when ``actor`` may perform ``action`` on ``obj``.

    ``obj`` is None when the object does not exist yet; creating a new
    object is always allowed.  An object belongs to the tenant that created
    it; no other tenant may read it, overwrite it or delete it.

    ``action`` is one of "read", "write" or "delete" and is kept in the
    signature so that a finer policy can be added later without touching
    the call sites.
    """
    if obj is None:
        return True
    return obj.owner == actor
