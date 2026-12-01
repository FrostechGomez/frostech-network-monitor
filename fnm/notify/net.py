"""Outbound connections that tolerate broken IPv6.

Many home networks advertise IPv6 but cannot actually reach the internet over
it. Python's default ``socket.create_connection`` tries addresses in resolver
order and waits the full timeout on each, so a dead IPv6 route can delay every
notification by tens of seconds. Here IPv4 is tried first and each attempt has
a short connect timeout.
"""

from __future__ import annotations

import http.client
import socket
import ssl
import urllib.request

CONNECT_TIMEOUT = 5.0


def create_connection(host: str, port: int, timeout: float | None = None,
                      source_address=None) -> socket.socket:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    infos.sort(key=lambda i: 0 if i[0] == socket.AF_INET else 1)
    last: OSError | None = None
    for family, socktype, proto, _, addr in infos:
        sock = socket.socket(family, socktype, proto)
        try:
            sock.settimeout(min(CONNECT_TIMEOUT, timeout) if timeout else CONNECT_TIMEOUT)
            if source_address:
                sock.bind(source_address)
            sock.connect(addr)
            sock.settimeout(timeout)
            return sock
        except OSError as exc:
            last = exc
            sock.close()
    raise last or OSError(f"cannot resolve {host}")


class _HTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        sock = create_connection(self.host, self.port, self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self):
        super().__init__(context=ssl.create_default_context())

    def https_open(self, req):
        return self.do_open(_HTTPSConnection, req, context=self._context)


opener = urllib.request.build_opener(_HTTPSHandler())
