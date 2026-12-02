"""Host name discovery (``fnm-names``).

Each source is a small module with a pure parser (unit-tested with captured
packets/files) and a lookup function that does at most one short network
round-trip. :mod:`fnm.names.resolver` runs them outside the ARP scan loop.
"""

SOURCES = ("dhcp", "mdns", "netbios", "dns")
# When several sources know a device, the first one in this order wins. "router"
# (the router's client list, :mod:`fnm.router`) comes first: it carries the labels
# people gave their devices in the router.
PRIORITY = {"router": 0, "dhcp": 1, "mdns": 2, "netbios": 3, "dns": 4}
