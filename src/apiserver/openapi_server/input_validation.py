"""Input validation helpers (pure functions, no DB/framework imports).

Used to reject injection payloads at the API boundary. Keep this module
dependency-free so it is unit-testable offline.
"""
import re

# DNS-1123 label: k8s namespace names derived from user input.
_DNS_LABEL_RE = re.compile(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?\Z")


def is_valid_dns_label(name):
    """True if name is a valid DNS-1123 label (max 63 chars)."""
    return (isinstance(name, str) and 1 <= len(name) <= 63
            and _DNS_LABEL_RE.match(name) is not None)
