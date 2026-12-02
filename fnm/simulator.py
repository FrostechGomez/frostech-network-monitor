"""Simulated network used for development and demos.

ALL DATA PRODUCED HERE IS FICTITIOUS:
* IPs come from TEST-NET-1 (192.0.2.0/24, RFC 5737, reserved for documentation).
* Fixed MACs come from 00:00:5e:00:53:xx (RFC 7042, reserved for documentation).
* Vendor names are prefixed with "[SIM]".
"""

from __future__ import annotations

import hashlib

from .arpscan import Host, ScanResult

SIM_IFACE = "sim0"
SIM_CIDR = "192.0.2.0/24"

# (mac, last octet, vendor, presence probability, appears_after_slot)
_DEVICES = [
    ("00:00:5e:00:53:01", 1, "[SIM] Router Vendor", 1.0, 0),
    ("00:00:5e:00:53:02", 2, "[SIM] Raspberry Pi Trading", 1.0, 0),
    ("00:00:5e:00:53:10", 10, "[SIM] NAS Maker", 1.0, 0),
    ("00:00:5e:00:53:11", 11, "[SIM] Smart TV Corp", 0.7, 0),
    ("00:00:5e:00:53:12", 12, "[SIM] Printer Inc", 0.6, 0),
    ("00:00:5e:00:53:13", 13, "[SIM] Desktop Builder", 0.8, 0),
    ("00:00:5e:00:53:14", 14, "[SIM] Laptop Co", 0.75, 0),
    ("00:00:5e:00:53:15", 15, "[SIM] Smart Plug Ltd", 1.0, 0),
    ("00:00:5e:00:53:16", 16, "[SIM] Smart Plug Ltd", 1.0, 0),
    ("00:00:5e:00:53:17", 17, "[SIM] IP Camera Co", 0.97, 0),
    ("00:00:5e:00:53:18", 18, "[SIM] Game Console Co", 0.4, 0),
    ("00:00:5e:00:53:19", 19, "[SIM] Speaker Co", 0.9, 0),
    ("00:00:5e:00:53:20", 20, "[SIM] Access Point Co", 1.0, 0),
    ("da:00:5e:00:53:21", 21, None, 0.55, 0),     # phone with private MAC
    ("de:00:5e:00:53:22", 22, None, 0.5, 0),      # phone with private MAC
    ("00:00:5e:00:53:30", 30, "[SIM] Tablet Co", 0.5, 3),
    ("00:00:5e:00:53:40", 40, "[SIM] Unknown IoT", 0.85, 6),
    ("ce:00:5e:00:53:41", 41, None, 0.6, 9),
]


ROTATING_MACS = ("da:00:5e:00:53:23", "de:00:5e:00:53:24")
ROTATE_AT = 200   # ~4 days into the 7-day seeded history


def _roll(*parts: object) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:4], "big") / 0xFFFFFFFF


def scan(scan_index: int) -> ScanResult:
    """Return the simulated hosts for the ``scan_index``-th scan (0-based)."""
    hosts: list[Host] = []
    for mac, octet, vendor, prob, after in _DEVICES:
        if scan_index < after:
            continue
        # Presence is decided in "sessions" of 5 scans, like a real device that
        # stays connected for a while, instead of flipping on every scan.
        if _roll(mac, scan_index // 5) > prob:
            continue
        last = octet
        if octet == 30 and (scan_index // 12) % 2 == 1:   # tablet gets a new DHCP lease
            last = 130
        hosts.append(Host(ip=f"192.0.2.{last}", mac=mac, vendor=vendor))
    # A phone that switches to a new private MAC once (same DHCP name), like
    # iOS/Android "rotating" addresses: FNM should suggest merging the two.
    rotating = ROTATING_MACS[scan_index >= ROTATE_AT]
    if _roll(rotating, scan_index // 5) <= 0.8:
        hosts.append(Host(ip="192.0.2.23", mac=rotating, vendor=None))
    return ScanResult(hosts=hosts, duplicates=[], raw_lines=len(hosts))


# Fictitious host names per source. Some devices have none, like real ones.
_NAMES = {
    "00:00:5e:00:53:01": {"dns": "sim-router", "mdns": "sim-router"},
    "00:00:5e:00:53:02": {"mdns": "sim-pi", "dhcp": "sim-pi", "dns": "sim-pi"},
    "00:00:5e:00:53:10": {"mdns": "SIM-NAS", "netbios": "SIM-NAS", "dhcp": "sim-nas"},
    "00:00:5e:00:53:11": {"mdns": "Sim-Living-Room-TV"},
    "00:00:5e:00:53:12": {"mdns": "SIM-Printer-1F", "dhcp": "SIMPRN01"},
    "00:00:5e:00:53:13": {"netbios": "SIM-DESKTOP", "dhcp": "sim-desktop", "dns": "sim-desktop"},
    "00:00:5e:00:53:14": {"mdns": "Sim-Laptop", "dhcp": "sim-laptop"},
    "00:00:5e:00:53:17": {"dhcp": "sim-cam-entrance"},
    "00:00:5e:00:53:19": {"mdns": "Sim-Kitchen-Speaker"},
    "da:00:5e:00:53:21": {"dhcp": "sim-phone-a"},
    "da:00:5e:00:53:23": {"dhcp": "sim-phone-b", "mdns": "Sim-Phone-B"},
    "de:00:5e:00:53:24": {"dhcp": "sim-phone-b", "mdns": "Sim-Phone-B"},
    "00:00:5e:00:53:30": {"mdns": "Sim-Tablet", "dhcp": "sim-tablet"},
}


def names(mac: str) -> dict[str, str]:
    """Simulated mDNS/NetBIOS/DNS answers for ``mac`` (fictitious)."""
    return dict(_NAMES.get(mac, {}))


def dhcp_names() -> dict[str, str]:
    """Simulated DHCP lease file: ``{mac: hostname}`` (fictitious)."""
    return {mac: n["dhcp"] for mac, n in _NAMES.items() if "dhcp" in n}


# Fictitious router client list (what fnm.router would read from the router).
_ROUTER = {
    "00:00:5e:00:53:10": {"label": "[SIM] NAS del estudio", "interface": "wired"},
    "00:00:5e:00:53:13": {"hostname": "sim-desktop", "interface": "wired"},
    "00:00:5e:00:53:30": {"hostname": "sim-tablet", "label": "[SIM] Tableta de la cocina",
                          "interface": "wifi", "ssid": "SIM-WIFI"},
    "00:00:5e:00:53:40": {"label": "[SIM] Enchufe del calentador", "interface": "wifi", "ssid": "SIM-IOT"},
    "da:00:5e:00:53:21": {"hostname": "sim-phone-a", "interface": "wifi", "ssid": "SIM-WIFI"},
}


def router_clients() -> list:
    """Simulated router client list (fictitious)."""
    from .router import RouterClient
    return [RouterClient(mac=mac, active=True, **info) for mac, info in _ROUTER.items()]


# Fictitious services / UPnP descriptions per device (what fnm-names would hear).
_IDENTITY = {
    "00:00:5e:00:53:01": {"ssdp": {"urn:schemas-upnp-org:device:InternetGatewayDevice:2": "[SIM] Router"},
                          "manufacturer": "[SIM] Router Vendor", "model": "SIM-RT1"},
    "00:00:5e:00:53:10": {"mdns": {"_smb._tcp": "SIM-NAS", "_adisk._tcp": "SIM-NAS", "_http._tcp": None}},
    "00:00:5e:00:53:11": {"mdns": {"_googlecast._tcp": "Sim Living Room TV"},
                          "ssdp": {"urn:dial-multiscreen-org:device:dial:1": "Sim Living Room TV"},
                          "manufacturer": "[SIM] Smart TV Corp", "model": "SIM TV 55"},
    "00:00:5e:00:53:12": {"mdns": {"_ipp._tcp": "SIM Printer 1F", "_uscan._tcp": None},
                          "model": "SIM LaserJet 100"},
    "00:00:5e:00:53:14": {"mdns": {"_airplay._tcp": "Sim Laptop", "_companion-link._tcp": None},
                          "model": "MacBookAir10,1"},
    "00:00:5e:00:53:17": {"ssdp": {"urn:schemas-upnp-org:device:DigitalSecurityCamera:1": "Sim Entrance"},
                          "manufacturer": "[SIM] IP Camera Co", "model": "SIM-CAM-2"},
    "00:00:5e:00:53:19": {"mdns": {"_spotify-connect._tcp": None, "_raop._tcp": "Sim Kitchen"}},
    "00:00:5e:00:53:15": {"mdns": {"_hap._tcp": "Sim Plug A"}},
    "00:00:5e:00:53:16": {"mdns": {"_hap._tcp": "Sim Plug B"}},
}


# Fictitious admin pages (what fnm-names would read with one GET /).
_WEB = {
    "00:00:5e:00:53:01": {"title": "[SIM] Router RT1 · Login", "server": "lighttpd", "port": 80},
    "00:00:5e:00:53:15": {"title": "[SIM] Smart Plug (Tasmota)", "server": None, "port": 80},
    "00:00:5e:00:53:17": {"title": "[SIM] Network Camera Web Service", "server": "webs", "port": 80},
    "00:00:5e:00:53:20": {"title": None, "realm": "[SIM] EAP225 Access Point", "server": None,
                          "port": 443, "https": True},
}
for _mac, _web in _WEB.items():
    _IDENTITY.setdefault(_mac, {})["web"] = _web


# Fictitious DHCP client messages (what fnm-dhcp would hear): (option 60, option 55).
_DHCP_CLIENT = {
    "00:00:5e:00:53:13": ("MSFT 5.0", "1,3,6,15,31,33,43,44,46,47,119,121,249,252"),
    "00:00:5e:00:53:14": (None, "1,121,3,6,15,108,114,119,252,95,44,46"),
    "da:00:5e:00:53:21": ("android-dhcp-14", "1,3,6,15,26,28,51,58,59,43,114,108"),
    "de:00:5e:00:53:22": ("android-dhcp-13", "1,3,6,15,26,28,51,58,59,43,114"),
    "da:00:5e:00:53:23": (None, "1,121,3,6,15,108,114,119,252,95,44,46"),
    "de:00:5e:00:53:24": (None, "1,121,3,6,15,108,114,119,252,95,44,46"),
    "00:00:5e:00:53:30": (None, "1,121,3,6,15,108,114,119,252,95,44,46"),
    "ce:00:5e:00:53:41": ("android-dhcp-12", "1,3,6,15,26,28,51,58,59,43"),
    "00:00:5e:00:53:40": ("udhcp 1.36.1", "1,3,6,12,15,28,42"),
}


def dhcp_observations(hosts) -> list:
    """Simulated DHCP requests from the hosts of a scan (fictitious)."""
    from .dhcp.packet import Observation
    out = []
    for h in hosts:
        if h.mac in _DHCP_CLIENT or "dhcp" in _NAMES.get(h.mac, {}):
            vendor, fp = _DHCP_CLIENT.get(h.mac, (None, None))
            out.append(Observation(mac=h.mac, msg_type="request", hostname=_NAMES.get(h.mac, {}).get("dhcp"),
                                   vendor_class=vendor, fingerprint=fp, requested_ip=h.ip))
    return out


def identity(mac: str) -> dict:
    """Simulated DNS-SD services / UPnP description for ``mac`` (fictitious)."""
    return {k: (dict(v) if isinstance(v, dict) else v) for k, v in _IDENTITY.get(mac, {}).items()}
