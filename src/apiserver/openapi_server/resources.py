"""Resource accounting for pipeline deployment.

Separates the reserved-resource computation (from the DB) and the node
allocatable/schedulable introspection from the controller. The reserved count
uses a real GROUP BY count (the previous code hardcoded ``1`` per type, which
under-counted reserved resources).
"""
import logging
import os
import subprocess

from sqlalchemy import func

logger = logging.getLogger(__name__)

INTROSPECTION_SCRIPT = os.environ.get("INTROSPECTION_SCRIPT", "./introspection.sh")


def node_resources(script=None):
    """Return allocatable/schedulable cpu/memory/gpu from the introspection script."""
    script = script or INTROSPECTION_SCRIPT

    def query(flag):
        return float(subprocess.check_output([script, flag]))

    return {
        "allocatable_cpu": query("-c"),
        "allocatable_memory": query("-m"),
        "allocatable_gpu": query("-g"),
        "schedulable_cpu": query("-C"),
        "schedulable_memory": query("-M"),
        "schedulable_gpu": query("-G"),
    }


def reserved_resources(Instance, InstanceType):
    """Sum cpu/memory/gpu reserved by all deployed instances (correct counts)."""
    total = {"cpu": 0, "memory": 0, "gpu": 0}
    rows = (Instance.query.with_entities(
                Instance.datatype, Instance.instance_type, func.count(Instance.instance_id))
            .group_by(Instance.datatype, Instance.instance_type).all())
    for _datatype, type_name, count in rows:
        itype = InstanceType.query.filter(InstanceType.type_name == type_name).one_or_none()
        if itype is None:
            continue
        total["cpu"] += count * itype.cpu
        total["memory"] += count * itype.memory
        total["gpu"] += count * (1 if itype.gpu else 0)
    return total


def can_allocate(reserved, needed, node):
    """True if the node can fit ``needed`` on top of ``reserved`` resources."""
    checks = [
        node["allocatable_cpu"] - reserved["cpu"] - needed["cpu"] >= 0,
        node["schedulable_cpu"] - needed["cpu"] >= 0,
        node["allocatable_memory"] - reserved["memory"] - needed["memory"] >= 0,
        node["schedulable_memory"] - needed["memory"] >= 0,
        node["allocatable_gpu"] - reserved["gpu"] - needed["gpu"] >= 0,
        node["schedulable_gpu"] - needed["gpu"] >= 0,
    ]
    return all(checks)
