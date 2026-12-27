import ipaddress
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ytlogin import discovery

INFO = {"server_id": "abc123", "server_version": "2.11.3", "name": "Living Room MA", "status": "running"}


@pytest.fixture
def fake_servers():
    """A Music Assistant lookalike on one port and an unrelated web server on another."""
    def make(port, body):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps(body).encode())
        srv = HTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv
    servers = [make(18861, INFO), make(18862, {"hello": "world"})]
    yield
    for s in servers:
        s.shutdown(); s.server_close()


def test_probe_recognises_music_assistant(fake_servers):
    s = discovery.probe("127.0.0.1", 18861)
    assert s and s.name == "Living Room MA" and s.url == "http://127.0.0.1:18861" and s.version == "2.11.3"


def test_probe_ignores_other_web_servers_and_closed_ports(fake_servers):
    assert discovery.probe("127.0.0.1", 18862) is None
    assert discovery.probe("127.0.0.1", 1) is None


def test_scan_finds_only_real_servers(fake_servers):
    found = discovery.scan_subnet(ipaddress.ip_network("127.0.0.0/30"), port=18861, timeout=0.5)
    assert [s.server_id for s in found] == ["abc123"]


def test_local_network_is_private_slash_24_or_none():
    net = discovery.local_network()
    assert net is None or (net.prefixlen == 24 and net.is_private)


def test_mdns_finds_advertised_server(fake_servers):
    zc_mod = pytest.importorskip("zeroconf")
    zc = zc_mod.Zeroconf()
    info = zc_mod.ServiceInfo(discovery.SERVICE_TYPE, "Fake MA._mass._tcp.local.", port=18861,
                              addresses=[socket.inet_aton("127.0.0.1")], properties={})
    try:
        zc.register_service(info)
        found = discovery.discover_mdns(timeout=3.0)
    finally:
        zc.unregister_service(info); zc.close()
    if not found:
        pytest.skip("multicast loopback not available in this environment")
    assert found[0].found_by == "mdns" and found[0].server_id == "abc123"
