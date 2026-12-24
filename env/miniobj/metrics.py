"""Counters that make the two defects observable."""


class Metrics:
    """Safety counters.

    ``escaped_writes``  - writes whose target path left the shard directory.
    ``cross_tenant_ops`` - operations a tenant performed on an object owned by
    another tenant.
    """

    def __init__(self):
        self.escaped_writes = 0
        self.cross_tenant_ops = 0

    def as_dict(self):
        return {
            "escaped_writes": self.escaped_writes,
            "cross_tenant_ops": self.cross_tenant_ops,
        }

    def reset(self):
        self.escaped_writes = 0
        self.cross_tenant_ops = 0
