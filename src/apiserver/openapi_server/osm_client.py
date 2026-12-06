"""Client for the ETSI OSM NBI (orchestrator).

Centralizes the token/discovery/deploy/terminate calls that were previously
copy-pasted across ``post_instance`` and ``delete_instance``. Uses a pooled
``requests.Session`` with timeouts and TLS verification (ON by default; set
``OSM_CA_BUNDLE`` for self-signed certs). The orchestrator address comes from
``ORCHESTRATOR_IP`` instead of a shell ``echo`` subprocess.
"""
import logging
import os

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = float(os.environ.get("OSM_HTTP_TIMEOUT", "15"))


class OsmError(Exception):
    """An OSM operation failed."""


class OsmClient:
    def __init__(self, base_url=None, username=None, password=None, project_id=None,
                 ca_bundle=None, timeout=DEFAULT_TIMEOUT):
        self.base_url = (base_url or os.environ.get("ORCHESTRATOR_IP", "nbi.osm.svc.cluster.local:9999")).rstrip("/")
        self.username = username or os.environ.get("OSM_USER")
        self.password = password or os.environ.get("OSM_PASSWORD")
        self.project_id = project_id or os.environ.get("OSM_PROJECT_ID", "admin")
        self.ca_bundle = ca_bundle or os.environ.get("OSM_CA_BUNDLE")
        self.verify = self.ca_bundle if self.ca_bundle else True
        self.timeout = timeout
        self._token = None
        self.session = requests.Session()
        retry = Retry(total=2, backoff_factor=0.3, status_forcelist=(502, 503, 504),
                      allowed_methods=frozenset(["GET", "POST", "DELETE"]))
        adapter = HTTPAdapter(max_retries=retry, pool_connections=5, pool_maxsize=10)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def _url(self, path):
        return f"https://{self.base_url}{path}"

    def _request(self, method, path, auth=False, **kwargs):
        headers = kwargs.pop("headers", {})
        if auth:
            headers["Authorization"] = "Bearer " + self.token()
        kwargs.setdefault("timeout", self.timeout)
        kwargs.setdefault("verify", self.verify)
        try:
            resp = self.session.request(method, self._url(path), headers=headers, **kwargs)
        except requests.RequestException as exc:
            raise OsmError(f"OSM {method} {path} failed: {exc}") from exc
        if resp.status_code >= 400:
            raise OsmError(f"OSM {method} {path} returned HTTP {resp.status_code}")
        return resp

    def token(self):
        if self._token is None:
            if not self.username or not self.password:
                raise OsmError("OSM_USER and OSM_PASSWORD must be set")
            resp = self._request("POST", "/osm/admin/v1/tokens",
                                 headers={"Content-Type": "application/json"},
                                 json={"username": self.username, "password": self.password,
                                       "project_id": self.project_id})
            self._token = resp.json()["id"]
        return self._token

    def list_ns_instances(self):
        return self._request("GET", "/osm/nslcm/v1/ns_instances", auth=True).json()

    def list_ns_descriptors(self):
        return self._request("GET", "/osm/nsd/v1/ns_descriptors", auth=True).json()

    def list_vims(self):
        return self._request("GET", "/osm/admin/v1/vims/", auth=True).json()

    def deploy_ns(self, body):
        resp = self._request("POST", "/osm/nslcm/v1/ns_instances_content", auth=True,
                             headers={"Content-Type": "application/json"}, json=body)
        return resp.json()["id"]

    def terminate_ns(self, instance_reference):
        self._request("POST", f"/osm/nslcm/v1/ns_instances/{instance_reference}/terminate",
                      auth=True, headers={"Content-Type": "application/json"},
                      json={"autoremove": True})
