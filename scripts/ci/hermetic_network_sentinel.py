"""Inert private-network feasibility probe; no provider code or real egress.

The synthetic negative controls dispatch CPython socket audit events directly,
not actual DNS, TCP or UDP operations. The only genuine network operation is
an IPv4 loopback handshake between child and parent within the container.
This is not a general-purpose test launcher or a complete egress audit guard.
"""
from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from collections import Counter


ALLOWED_ENV = {"PATH", "HOME", "LANG", "LC_CTYPE"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def is_loopback(address: object) -> bool:
    if isinstance(address, tuple):
        address = address[0] if address else None
    if address == "localhost":
        return True
    try:
        return ipaddress.ip_address(address).is_loopback
    except (TypeError, ValueError):
        return False


class EgressDenied(RuntimeError):
    """Synthetic or actual disallowed socket event; no host data in messages."""


class ProbeAudit:
    """Minimal audit-event subset for the sentinel, not a full-suite guard."""

    def __init__(self) -> None:
        self.denied: Counter[str] = Counter()

    def __call__(self, event: str, args: tuple[object, ...]) -> None:
        if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo"}:
            address = args[0]
        elif event in {"socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg"}:
            address = args[1]
        else:
            return
        if not is_loopback(address):
            self.denied[event] += 1
            raise EgressDenied("sentinel_nonloopback_event_denied")


def synthetic_controls(audit: ProbeAudit) -> None:
    # sys.audit emits the same event shape without invoking the kernel or DNS.
    events = [
        ("socket.getaddrinfo", ("sentinel.invalid", 443, 0, 0, 0)),
        ("socket.connect", (None, ("192.0.2.1", 443))),
        ("socket.connect", (None, ("2001:db8::1", 443, 0, 0))),
        ("socket.sendto", (None, ("198.51.100.2", 53))),
    ]
    before = sum(audit.denied.values())
    for event, args in events:
        try:
            sys.audit(event, *args)
        except EgressDenied:
            pass
        else:
            raise RuntimeError("synthetic_negative_control_not_denied")
    require(sum(audit.denied.values()) - before == len(events), "denial_counter_missing")
    sys.audit("socket.connect", None, ("127.0.0.1", 12345))
    sys.audit("socket.getaddrinfo", "localhost", 12345, 0, 0, 0)
    require(sum(audit.denied.values()) - before == len(events), "loopback_control_incorrectly_denied")


def clean_environment() -> None:
    require(set(os.environ) <= ALLOWED_ENV, "unexpected_environment_variable_present")
    require(os.environ.get("HOME") == "/tmp", "home_not_isolated")


def network_namespace() -> str:
    interfaces = {
        row.split(":", 1)[0].strip()
        for row in Path("/proc/net/dev").read_text().splitlines()[2:]
        if ":" in row
    }
    require(interfaces == {"lo"}, "non_loopback_interface_present")
    routes = [row.split() for row in Path("/proc/net/route").read_text().splitlines()[1:] if row.strip()]
    require(all(row[0] == "lo" and row[1] != "00000000" for row in routes), "nonprivate_ipv4_route_present")
    ipv6_routes = Path("/proc/net/ipv6_route")
    if ipv6_routes.exists():
        # Linux may expose a reject/default route on lo; it is not a usable
        # forwarding route. There must be no IPv6 route to another interface.
        for row in (line.split() for line in ipv6_routes.read_text().splitlines() if line.strip()):
            require(row[-1] == "lo", "nonprivate_ipv6_route_present")
            if row[0] == "0" * 32 and row[1] == "00":
                require(int(row[8], 16) & 0x200 != 0, "usable_ipv6_default_route_present")
    addresses = Path("/proc/net/if_inet6")
    ipv6 = addresses.read_text().splitlines() if addresses.exists() else []
    require(all(row.split()[-1] == "lo" for row in ipv6), "nonprivate_ipv6_address_present")
    # Docker's none driver normally has no IPv6 loopback address. The sentinel
    # verifies actual IPv4 roundtrip and reports the observed IPv6 situation.
    return "loopback-configured" if ipv6 else "loopback-absent"


def child(port: int) -> None:
    clean_environment()
    network_namespace()
    audit = ProbeAudit()
    sys.addaudithook(audit)
    synthetic_controls(audit)
    with socket.create_connection(("127.0.0.1", port), timeout=3) as client:
        client.sendall(b"marketos-sentinel")
    require(sum(audit.denied.values()) == 4, "unexpected_child_denial")


def container_probe() -> None:
    clean_environment()
    require(os.getuid() != 0, "sentinel_must_be_nonroot")
    ipv6 = network_namespace()
    audit = ProbeAudit()
    sys.addaudithook(audit)
    synthetic_controls(audit)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.settimeout(5)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        # The child repeats the checks and installs its own hook before a real
        # private loopback connection. No external process or provider code.
        result = subprocess.run(
            [sys.executable, "-IB", str(Path(__file__)), "--child", str(port)],
            close_fds=True, timeout=8, check=False,
        )
        require(result.returncode == 0, "loopback_child_failed")
        with listener.accept()[0] as peer:
            peer.settimeout(3)
            payload = bytearray()
            while len(payload) < len(b"marketos-sentinel"):
                block = peer.recv(64)
                if not block:
                    break
                payload.extend(block)
            require(payload == b"marketos-sentinel", "loopback_payload_mismatch")
    require(sum(audit.denied.values()) == 4, "unexpected_parent_denial")
    print(json.dumps({"sentinel": "pass", "interfaces": ["lo"], "ipv4_loopback": "child-roundtrip", "ipv6": ipv6, "synthetic_denials": {"parent": 4, "child": 4}}, sort_keys=True))


def local_synthetic_only() -> None:
    # No network syscalls and no claim of kernel isolation in scratch.
    clean_environment()
    audit = ProbeAudit()
    sys.addaudithook(audit)
    synthetic_controls(audit)
    print(json.dumps({"synthetic_audit_controls": "pass", "denied": 4}, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1:] == ["--synthetic-only"]:
        local_synthetic_only()
    elif len(sys.argv) == 3 and sys.argv[1] == "--child":
        child(int(sys.argv[2]))
    elif len(sys.argv) == 1:
        container_probe()
    else:
        raise SystemExit("unknown_sentinel_mode")
