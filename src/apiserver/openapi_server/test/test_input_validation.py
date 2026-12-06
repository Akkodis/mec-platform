"""Offline unit tests for apiserver input validation (WP3)."""
import unittest

from openapi_server.input_validation import is_valid_dns_label


class DnsLabelTest(unittest.TestCase):
    def test_valid(self):
        for name in ("cits", "small", "cits-small", "video-advanced"):
            self.assertTrue(is_valid_dns_label(name), name)

    def test_json_injection_rejected(self):
        for payload in ('cits", "nsdId": "evil', 'cits"', "a b", "a;b",
                        "../etc", "CITS", "", None, "a" * 64):
            self.assertFalse(is_valid_dns_label(payload), repr(payload))


if __name__ == "__main__":
    unittest.main()
