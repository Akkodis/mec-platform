"""Dataflow registration against the Cloud Platform database.

Uses the pooled, context-managed connections from :mod:`openapi_server.db`
(SQLAlchemy 2.x style) instead of a module-level engine/global connection.
"""
import json
import logging
import time

import sqlalchemy as db

from openapi_server import db as database

logger = logging.getLogger(__name__)


def _dataflows():
    return database.get_table("dataflows")


def _topics():
    return database.get_table("topics")


def _pipelines():
    return database.get_table("pipelines")


def _parse_extra_attributes(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        # Legacy payloads used single quotes; normalize as a fallback.
        return json.loads(raw.replace("'", '"'))


def applyRules(dataflow):
    """Apply pipeline rules for the dataflow's datatype, if any."""
    pipelines = _pipelines()
    with database.connection() as conn:
        result = conn.execute(
            db.select(pipelines).where(pipelines.c.filterDataType == dataflow["dataType"])
        ).fetchone()
    if result is None:
        return dataflow
    rules = result._mapping["pipelineRules"]
    if isinstance(rules, str):
        rules = json.loads(rules)
    for key in rules:
        dataflow[key] = rules[key]
    return dataflow


def _dataflow_json(body, counter, include_registration):
    now = int(time.time() * 1000)
    data = {
        "dataType": body.data_type_info.data_type,
        "dataSubType": body.data_type_info.data_sub_type,
        "dataFormat": body.data_info.data_format,
        "dataSampleRate": body.data_info.data_sample_rate,
        "licenseGeolimit": body.license_info.license_geo_limit,
        "licenseType": body.license_info.license_type,
        "locationQuadkey": body.data_source_info.source_location_info.location_quadkey,
        "locationLatitude": body.data_source_info.source_location_info.location_latitude,
        "locationLongitude": body.data_source_info.source_location_info.location_longitude,
        "locationCountry": body.data_source_info.source_location_info.location_country,
        "timeLastUpdate": now,
        "timeZone": body.data_source_info.source_timezone,
        "timeStratumLevel": body.data_source_info.source_stratum_level,
        "extraAttributes": _parse_extra_attributes(body.data_info.extra_attributes),
        "sourceId": body.data_source_info.source_id,
        "sourceType": body.data_source_info.source_type,
        "dataflowDirection": body.data_info.data_flow_direction,
        "counter": counter,
    }
    if include_registration:
        data["timeRegistration"] = now
    return data


def _count_matching_topics(conn, body):
    topics = _topics()
    counter = 0
    for row in conn.execute(db.select(topics)).fetchall():
        t = row._mapping
        if (t["dataType"] == body.data_type_info.data_type
            and (t["dataSubType"] == body.data_type_info.data_sub_type or t["dataSubType"] is None)
            and (t["dataFormat"] == body.data_info.data_format or t["dataFormat"] is None)
            and (t["sourceId"] == body.data_source_info.source_id or t["sourceId"] is None)
            and (t["sourceType"] == body.data_source_info.source_type or t["sourceType"] is None)
            and (t["locationCountry"] == body.data_source_info.source_location_info.location_country
                 or t["locationCountry"] is None)
            and (t["locationQuadkey"] is None
                 or body.data_source_info.source_location_info.location_quadkey.startswith(t["locationQuadkey"]))):
            counter += 1
    return counter


def add_dataflow(body):  # noqa: E501
    """Register a dataflow; return its id, topic and whether a consumer is listening."""
    dataflows = _dataflows()
    try:
        with database.connection() as conn:
            counter = _count_matching_topics(conn, body)
            dataflow_json = applyRules(_dataflow_json(body, counter, include_registration=True))
            result = conn.execute(db.insert(dataflows).values(dataflow_json))
            local_id = result.inserted_primary_key[0]
        return {"id": local_id, "topic": body.data_type_info.data_type.lower(), "send": counter > 0}
    except Exception as exc:
        logger.exception("Could not register dataflow")
        return str(exc), 400


def delete_dataflow(dataflowid):  # noqa: E501
    """Delete a registered dataflow."""
    dataflows = _dataflows()
    with database.connection() as conn:
        conn.execute(db.delete(dataflows).where(dataflows.c.dataflowId == dataflowid))
    return {"Message": "Done"}


def update_dataflow(body, dataflowid):  # noqa: E501
    """Update a registered dataflow (keep-alive)."""
    dataflows = _dataflows()
    try:
        with database.connection() as conn:
            result = conn.execute(
                db.select(dataflows).where(dataflows.c.dataflowId == dataflowid)
            ).fetchone()
            if result is None:
                return {"error": "Item not found"}, 404
            counter = result._mapping["counter"]
            dataflow_json = applyRules(_dataflow_json(body, counter, include_registration=False))
            conn.execute(
                db.update(dataflows).where(dataflows.c.dataflowId == dataflowid).values(dataflow_json)
            )
        return {"id": dataflowid, "topic": body.data_type_info.data_type.lower(), "send": counter > 0}
    except Exception as exc:
        logger.exception("Could not update dataflow")
        return str(exc), 400
