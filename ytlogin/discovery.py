"""Find Music Assistant servers on the local network.

1. mDNS: Music Assistant advertises itself as _mass._tcp. Fast and exact, but some networks block multicast.
2. Fallback: look at port 8095 on every address of the computer's own /24 subnet. Only GET /info is
   sent, and only to this computer's own local network.
Every candidate is confirmed through /info, so only real Music Assistant servers are returned.
"""

from __future__ import annotations

import ipaddress
import json
import socket
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

DEFAULT_PORT = 8095
SERVICE_TYPE = "_mass._tcp.local."


@dataclass(frozen=True)
class Server:
    name: str
    url: str
    version: str
    server_id: str
    found_by: str  # "mdns" or "scan"

    @property
    def label(self) -> str:
        return f"{self.name} ({self.url}, v{self.version})"


def probe(host: str, port: int = DEFAULT_PORT, timeout: float = 1.0, found_by: str = "scan") -> Server | None:
    """Return the server at host:port if it answers like Music Assistant, else None."""
    url = f"http://{host}:{port}"
    try:
        with urllib.request.urlopen(f"{url}/info", timeout=timeout) as resp:
            data = json.load(resp)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or "server_version" not in data or "server_id" not in data:
        return None
    return Server(
        name=str(data.get("name") or "Music Assistant"),
        url=url,
        version=str(data["server_version"]),
        server_id=str(data["server_id"]),
        found_by=found_by,
    )


def discover_mdns(timeout: float = 3.0) -> list[Server]:
    try:
        from zeroconf import ServiceBrowser, Zeroconf  # noqa: PLC0415
    except ImportError:
        return []
    found: dict[str, Server] = {}
    lock = threading.Lock()
    zc = Zeroconf()

    class Listener:
        def _handle(self, zeroconf, type_, name):
            info = zeroconf.get_service_info(type_, name, timeout=2000)
            if not info:
                return
            for addr in info.parsed_addresses():
                if ":" in addr:  # skip IPv6
                    continue
                server = probe(addr, info.port or DEFAULT_PORT, found_by="mdns")
                if server:
                    with lock:
                        found.setdefault(server.server_id, server)
                    return

        def add_service(self, zeroconf, type_, name):
            self._handle(zeroconf, type_, name)

        def update_service(self, zeroconf, type_, name):
            self._handle(zeroconf, type_, name)

        def remove_service(self, *_):
            pass

    try:
        browser = ServiceBrowser(zc, SERVICE_TYPE, Listener())
        time.sleep(timeout)
        browser.cancel()
    finally:
        zc.close()
    return list(found.values())


def local_network() -> ipaddress.IPv4Network | None:
    """This computer's own /24, found by asking the OS which address it would use to reach the outside."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # documentation address; nothing is sent
            ip = s.getsockname()[0]
    except OSError:
        return None
    addr = ipaddress.ip_address(ip)
    if not addr.is_private:
        return None
    return ipaddress.ip_network(f"{ip}/24", strict=False)


def scan_subnet(network: ipaddress.IPv4Network, port: int = DEFAULT_PORT, timeout: float = 0.7,
                workers: int = 64) -> list[Server]:
    hosts = [str(h) for h in network.hosts()]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = pool.map(lambda h: probe(h, port, timeout, "scan"), hosts)
    return [r for r in results if r]


def discover(mdns_timeout: float = 3.0) -> list[Server]:
    """mDNS first; scan the local /24 only when mDNS found nothing."""
    servers = discover_mdns(mdns_timeout)
    if servers:
        return servers
    network = local_network()
    return scan_subnet(network) if network else []
