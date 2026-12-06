"""Pipeline-instance operations, orchestrated through ETSI OSM.

``post_instance`` is decomposed into small helpers and uses
:mod:`openapi_server.osm_client` (HTTP) and :mod:`openapi_server.resources`
(accounting) instead of a single 230-line function with inline HTTP and shell
calls.
"""
import logging
import uuid

from sqlalchemy.exc import NoResultFound

from openapi_server import resources
from openapi_server.config.config import db
from openapi_server.input_validation import is_valid_dns_label
from openapi_server.models.instance import Instance, InstanceSchema  # noqa: E501
from openapi_server.models.instance_type import InstanceType
from openapi_server.osm_client import OsmClient, OsmError

logger = logging.getLogger(__name__)

VIM_NAME = "5gmeta-vim"


def _needed_resources(type_name):
    itype = InstanceType.query.filter(InstanceType.type_name == type_name).one()
    return {"cpu": itype.cpu, "memory": itype.memory, "gpu": 1 if itype.gpu else 0}


def _helm_values(payload, needed):
    name = payload["datatype"] + "-" + payload["instance_type"]
    resources_block = {
        "cpu": str(needed["cpu"]),
        "memory": str(needed["memory"]) + "Gi",
    }
    return {
        "fullnameOverride": name,
        "resources": {
            "limits": {**resources_block, "nvidia.com/gpu": str(needed["gpu"])},
            "requests": dict(resources_block),
        },
        "quota": {
            "enabled": True,
            "limits": dict(resources_block),
            "requests": {**resources_block, "nvidia.com/gpu": str(needed["gpu"])},
        },
        "osm_env": [
            {"name": "INSTANCE_TYPE", "value": str(payload["instance_type"])},
            {"name": "TOPIC_READ", "value": str(payload["datatype"])},
            {"name": "TOPIC_WRITE", "value": name},
            {"name": "ENABLE_NV", "value": "True" if needed["gpu"] == 1 else "False"},
        ],
    }


def _ns_body(payload, nsd_id, vim_id, values):
    name = payload["datatype"] + "-" + payload["instance_type"]
    return {
        "nsName": name,
        "nsdId": nsd_id,
        "vimAccountId": vim_id,
        "additionalParamsForVnf": [{
            "member-vnf-index": "1",
            "additionalParamsForKdu": [{
                "kdu_name": payload["datatype"],
                "k8s-namespace": name,
                "additionalParams": values,
            }],
        }],
    }


def post_instance(payload):  # noqa: E501
    """Deploy a pipeline instance."""
    if InstanceType.query.filter(InstanceType.type_name == payload["instance_type"]).one_or_none() is None:
        return "The selected instance type is not available on this Edge Server", 404
    if not is_valid_dns_label(payload["datatype"]) or not is_valid_dns_label(payload["instance_type"]):
        return "Invalid datatype or instance_type", 400

    try:
        osm = OsmClient()
        ns_name = payload["datatype"] + "-" + payload["instance_type"]

        existing = next((ns for ns in osm.list_ns_instances() if ns.get("name") == ns_name), None)
        if existing is not None:
            instance_reference = existing.get("id") or existing.get("_id")
        else:
            needed = _needed_resources(payload["instance_type"])
            reserved = resources.reserved_resources(Instance, InstanceType)
            node = resources.node_resources()
            if not resources.can_allocate(reserved, needed, node):
                return "There are not enough resources to deploy the instance", 501

            descriptors = osm.list_ns_descriptors()
            descriptor = next((d for d in descriptors if d.get("name") == payload["datatype"]), None)
            if descriptor is None:
                return "The selected datatype is not available on this Edge Server", 404
            vim = next((v for v in osm.list_vims() if v.get("name") == VIM_NAME), None)
            if vim is None:
                return "No VIM configured on this Edge Server", 502

            body = _ns_body(payload, descriptor["_id"], vim["_id"], _helm_values(payload, needed))
            instance_reference = osm.deploy_ns(body)

        payload["instance_reference"] = instance_reference
        payload["instance_id"] = str(uuid.uuid1())
        schema = InstanceSchema()
        new_instance = schema.load(payload)
        db.session.add(new_instance)
        db.session.commit()
        return schema.dump(new_instance), 200
    except OsmError as exc:
        logger.error("Orchestration failed: %s", exc)
        return "Error orchestrating the pipeline instance", 502
    except NoResultFound:
        return "The selected instance type is not available on this Edge Server", 404
    except Exception:
        logger.exception("Could not deploy instance")
        return "Invalid instance", 400


def get_instances():  # noqa: E501
    """Get the deployed instances."""
    data = InstanceSchema(many=True).dump(Instance.query.all())
    return data, 200


def get_instance(instance_id):  # noqa: E501
    """Get a specific instance information."""
    try:
        instance = Instance.query.filter(Instance.instance_id == instance_id).one()
        return InstanceSchema().dump(instance), 200
    except NoResultFound:
        return "Instance not found", 404


def delete_instance(instance_id):  # noqa: E501
    """Delete an instance (and its pipeline if it is the last of its kind)."""
    try:
        instance = Instance.query.filter(Instance.instance_id == instance_id).one()
    except NoResultFound:
        return "Instance not found", 404

    pipeline_number = Instance.query.filter(
        (Instance.instance_type == instance.instance_type) & (Instance.datatype == instance.datatype)
    ).count()

    if pipeline_number <= 1:
        try:
            OsmClient().terminate_ns(instance.instance_reference)
        except OsmError as exc:
            logger.error("Could not terminate pipeline %s: %s", instance.instance_reference, exc)
            return "Error terminating the pipeline instance", 502

    db.session.delete(instance)
    db.session.commit()
    return "Instance successfully deleted", 200
