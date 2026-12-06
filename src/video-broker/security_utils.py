"""Pure security helpers for the video broker (no third-party imports).

Keep this module dependency-free so it is unit-testable offline.
"""
import re

# DNS-1123 label: used for k8s namespace names derived from API input.
_DNS_LABEL_RE = re.compile(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?\Z")
# Plain decimal number (no whitespace, exponents, inf/nan).
_NUMBER_RE = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?\Z")


def sanitize_source_id(value):
    """Normalize an AMQP sourceId property to a plain integer string.

    The value comes from an untrusted AMQP message property and is used to
    build subprocess arguments; anything that is not a number is rejected.
    Raises ValueError on invalid input.
    """
    if isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str) or _NUMBER_RE.match(value) is None:
        raise ValueError("Invalid sourceId: %r" % (value,))
    try:
        return str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Invalid sourceId: %r" % (value,))


def build_webrtc_rx_command(source_id, port, server="ws://localhost:8443"):
    """Build the webrtcRX argument list (never a shell string).

    source_id is validated; port must be an int. Returns a list suitable for
    subprocess.Popen without shell=True.
    """
    source_id = sanitize_source_id(source_id)
    port = int(port)
    if not (0 < port < 65536):
        raise ValueError("Invalid UDP port: %r" % (port,))
    return [
        "./webrtcRX",
        "--self-id=peer" + source_id,
        "--report-period=0",
        "--disable-ssl",
        "--server=" + server,
        "--udp=%i" % port,
    ]


def is_valid_dns_label(name):
    """True if name is a valid DNS-1123 label (max 63 chars)."""
    return (isinstance(name, str) and 1 <= len(name) <= 63
            and _DNS_LABEL_RE.match(name) is not None)
