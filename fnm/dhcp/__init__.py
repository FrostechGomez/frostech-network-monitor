"""Passive DHCP listening (``fnm-dhcp``).

When a device joins the network it broadcasts a DHCP DISCOVER/REQUEST that every
host on the segment receives. Those packets carry the name the device gives
itself (option 12/81), its DHCP client (option 60, e.g. ``android-dhcp-14`` or
``MSFT 5.0``) and the list of options it asks for (option 55), which is
characteristic of each operating system. ``fnm-dhcp`` only listens: it never
sends a packet, and it stores what it hears in ``dhcp_clients``.
"""
