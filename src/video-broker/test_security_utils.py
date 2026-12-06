"""Offline unit tests for video-broker security helpers (WP3)."""
import unittest

from security_utils import (
    sanitize_source_id, build_webrtc_rx_command, is_valid_dns_label,
)


class SourceIdTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(sanitize_source_id("54"), "54")
        self.assertEqual(sanitize_source_id(54), "54")
        self.assertEqual(sanitize_source_id("54.0"), "54")

    def test_injection_rejected(self):
        for payload in ("54; rm -rf /", "$(touch /tmp/pwned)", "54`id`",
                        "54\n", "abc", "", None, "inf"):
            with self.assertRaises(ValueError):
                sanitize_source_id(payload)


class CommandBuildTest(unittest.TestCase):
    def test_argument_list(self):
        cmd = build_webrtc_rx_command("54", 5054)
        self.assertIsInstance(cmd, list)
        self.assertEqual(cmd[0], "./webrtcRX")
        self.assertIn("--self-id=peer54", cmd)
        self.assertIn("--udp=5054", cmd)
        # no shell metacharacters can survive: every arg is a separate item
        for arg in cmd:
            self.assertNotIn(";", arg)

    def test_injection_rejected(self):
        with self.assertRaises(ValueError):
            build_webrtc_rx_command("54; touch /tmp/pwned", 5054)
        with self.assertRaises(ValueError):
            build_webrtc_rx_command("54", 99999)


class DnsLabelTest(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(is_valid_dns_label("cits-small"))

    def test_invalid(self):
        for payload in ('cits","x":"y', "../etc", "CITS", "-bad", "a" * 64,
                        "", None):
            self.assertFalse(is_valid_dns_label(payload))


if __name__ == "__main__":
    unittest.main()
