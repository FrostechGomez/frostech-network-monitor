"""One-shot UDP request/response with a hard timeout."""

from __future__ import annotations

import socket
import time
from typing import Callable, TypeVar

T = TypeVar("T")


def exchange(host: str, port: int, payload: bytes, timeout: float,
             parse: Callable[[bytes], T]) -> T | None:
    """Send ``payload`` and return ``parse(reply)`` for the first reply from ``host``.

    Replies from other addresses or that fail to parse are ignored until the
    deadline. Network errors return ``None``: a missing name is never an error.
    """
    deadline = time.monotonic() + timeout
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(payload, (host, port))
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                s.settimeout(left)
                data, addr = s.recvfrom(4096)
                if addr[0] != host:
                    continue
                try:
                    return parse(data)
                except ValueError:
                    continue
    except OSError:
        return None
