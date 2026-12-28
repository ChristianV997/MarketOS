"""Keep the ordinary suite off the network.

Adapters fall back quietly when a host is unreachable, so a test that reaches the
internet passes or fails with that site's mood. Loopback stays open; the separately
authorized live integration lane is exempt.
"""
import socket

import pytest

_LOOPBACK = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "", None}


@pytest.fixture(autouse=True)
def _no_outside_network(request, monkeypatch):
    if request.config.getoption("--marketos-live-integration"):
        return
    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def _outside(sock, address):
        return isinstance(address, tuple) and sock.family != socket.AF_UNIX and address[0] not in _LOOPBACK

    def getaddrinfo(host, *args, **kwargs):
        if host not in _LOOPBACK:
            raise socket.gaierror(f"tests run offline: {host}")
        return real_getaddrinfo(host, *args, **kwargs)

    def connect(sock, address):
        if _outside(sock, address):
            raise ConnectionRefusedError(f"tests run offline: {address[0]}")
        return real_connect(sock, address)

    def connect_ex(sock, address):
        if _outside(sock, address):
            return 111
        return real_connect_ex(sock, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Every test client has the same address, so counts left by earlier tests would refuse later ones."""
    from backend.security.rate_limit import reset_rate_limits_for_tests

    reset_rate_limits_for_tests()
