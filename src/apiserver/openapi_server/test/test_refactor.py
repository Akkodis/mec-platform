"""Offline unit tests for the MEC apiserver refactor (no DB/network needed)."""
import json
import unittest
from types import SimpleNamespace
from unittest import mock

from openapi_server import resources
from openapi_server.osm_client import OsmClient, OsmError
from openapi_server.controllers import instances_controller as ic
from openapi_server.controllers import registration_api_controller as reg


class CanAllocateTest(unittest.TestCase):
    def setUp(self):
        self.node = {"allocatable_cpu": 8, "schedulable_cpu": 6,
                     "allocatable_memory": 16, "schedulable_memory": 12,
                     "allocatable_gpu": 2, "schedulable_gpu": 1}
        self.reserved = {"cpu": 2, "memory": 4, "gpu": 0}

    def test_fits(self):
        self.assertTrue(resources.can_allocate(self.reserved, {"cpu": 2, "memory": 4, "gpu": 1}, self.node))

    def test_not_enough_schedulable_cpu(self):
        self.assertFalse(resources.can_allocate(self.reserved, {"cpu": 7, "memory": 1, "gpu": 0}, self.node))

    def test_not_enough_gpu(self):
        self.assertFalse(resources.can_allocate(self.reserved, {"cpu": 1, "memory": 1, "gpu": 2}, self.node))


class ReservedResourcesTest(unittest.TestCase):
    def test_counts_are_not_hardcoded(self):
        # two instances of a 2-cpu type must reserve 4 cpu (old code hardcoded 1/type)
        rows = [("cits", "small", 2)]
        Instance = mock.MagicMock()
        Instance.query.with_entities.return_value.group_by.return_value.all.return_value = rows
        itype = SimpleNamespace(cpu=2, memory=2, gpu=False)
        InstanceType = mock.MagicMock()
        InstanceType.query.filter.return_value.one_or_none.return_value = itype
        total = resources.reserved_resources(Instance, InstanceType)
        self.assertEqual(total["cpu"], 4)
        self.assertEqual(total["memory"], 4)
        self.assertEqual(total["gpu"], 0)


class NodeResourcesTest(unittest.TestCase):
    def test_parses_script_output(self):
        with mock.patch.object(resources.subprocess, "check_output", return_value=b"4.0"):
            node = resources.node_resources(script="./introspection.sh")
        self.assertEqual(node["allocatable_cpu"], 4.0)
        self.assertEqual(node["schedulable_gpu"], 4.0)


class FakeResponse:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


class OsmClientTest(unittest.TestCase):
    def _client(self):
        return OsmClient(base_url="osm:9999", username="u", password="p")

    def test_token_and_deploy(self):
        c = self._client()
        with mock.patch.object(c.session, "request") as req:
            req.return_value = FakeResponse(200, {"id": "tok"})
            self.assertEqual(c.token(), "tok")
            req.return_value = FakeResponse(200, {"id": "ns-1"})
            self.assertEqual(c.deploy_ns({"nsName": "x"}), "ns-1")

    def test_http_error_raises(self):
        c = self._client()
        with mock.patch.object(c.session, "request", return_value=FakeResponse(500, {})):
            with self.assertRaises(OsmError):
                c.list_ns_instances()

    def test_missing_credentials_raises(self):
        c = OsmClient(base_url="osm:9999", username="", password="")
        with self.assertRaises(OsmError):
            c.token()


class HelmValuesTest(unittest.TestCase):
    def test_values_and_body(self):
        payload = {"datatype": "cits", "instance_type": "small"}
        needed = {"cpu": 2, "memory": 2, "gpu": 0}
        values = ic._helm_values(payload, needed)
        self.assertEqual(values["fullnameOverride"], "cits-small")
        self.assertEqual(values["resources"]["limits"]["cpu"], "2")
        body = ic._ns_body(payload, "nsd-1", "vim-1", values)
        self.assertEqual(body["nsName"], "cits-small")
        self.assertEqual(body["nsdId"], "nsd-1")
        self.assertEqual(body["additionalParamsForVnf"][0]["additionalParamsForKdu"][0]["k8s-namespace"], "cits-small")
        # body must be JSON-serializable (no string concatenation of user input)
        json.dumps(body)


class RegistrationHelpersTest(unittest.TestCase):
    def test_parse_extra_attributes(self):
        self.assertEqual(reg._parse_extra_attributes('{"a": 1}'), {"a": 1})
        self.assertEqual(reg._parse_extra_attributes("{'a': 1}"), {"a": 1})
        self.assertIsNone(reg._parse_extra_attributes(None))

    def _body(self):
        return SimpleNamespace(
            data_type_info=SimpleNamespace(data_type="cits", data_sub_type="cam"),
            data_info=SimpleNamespace(data_format="json", data_sample_rate=1.0,
                                      extra_attributes=None, data_flow_direction="upload"),
            license_info=SimpleNamespace(license_geo_limit="Europe", license_type="open"),
            data_source_info=SimpleNamespace(
                source_timezone=2, source_stratum_level=3, source_id=1, source_type="vehicle",
                source_location_info=SimpleNamespace(location_quadkey="120202", location_country="France",
                                                     location_latitude=43.6, location_longitude=1.43)))

    def test_dataflow_json_registration_flag(self):
        with_reg = reg._dataflow_json(self._body(), 0, include_registration=True)
        without = reg._dataflow_json(self._body(), 0, include_registration=False)
        self.assertIn("timeRegistration", with_reg)
        self.assertNotIn("timeRegistration", without)
        self.assertEqual(with_reg["dataType"], "cits")
        self.assertEqual(with_reg["counter"], 0)


if __name__ == "__main__":
    unittest.main()
