"""mDNS reverse lookup (RFC 6762 §5.1 "legacy unicast" query).

The PTR question for ``x.x.x.x.in-addr.arpa`` is sent straight to the
device's port 5353 from an ephemeral port, so the responder answers by
unicast to us. No multicast group membership, no privileges.
"""

from __future__ import annotations

from .clean import clean_name
from .dnswire import build_query, parse_ptr_answers, reverse_name
from .udp import exchange

PORT = 5353


def lookup(ip: str, timeout: float = 1.0) -> str | None:
    txid, query = build_query(reverse_name(ip))
    answers = exchange(ip, PORT, query, timeout, lambda b: parse_ptr_answers(b, txid))
    for a in answers or []:
        name = clean_name(a, ip)
        if name:
            return name
    return None
