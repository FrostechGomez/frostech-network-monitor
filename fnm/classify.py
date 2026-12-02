"""Guess a device's category from what it announces about itself.

Pure functions, no I/O. Evidence is tried from the most to the least specific
and the first rule that matches wins:

1. ``model``    — model string from mDNS TXT or UPnP (``AppleTV6,2``, ``Chromecast``)
2. ``mdns``     — DNS-SD service types (``_ipp._tcp`` → printer)
3. ``upnp``     — UPnP device type (``MediaRenderer``, ``InternetGatewayDevice``)
4. ``hostname`` — naming patterns (``iPhone``, ``DESKTOP-ABC1234``, ``HP3C52A1``)
5. ``vendor``   — OUI manufacturer (Espressif → IoT, Hikvision → camera)

The result carries a short ``reason`` (``"mdns:_ipp._tcp"``) shown in the UI
as «Auto · …». FNM only applies it to devices still in ``unknown`` whose
category no person has set (see :mod:`fnm.names.store`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Evidence:
    services: list[str] = field(default_factory=list)   # mDNS service types
    upnp_type: str | None = None
    model: str | None = None
    manufacturer: str | None = None                     # as announced (UPnP)
    hostname: str | None = None
    vendor: str | None = None                           # OUI
    os: str | None = None                               # from DHCP (fnm-dhcp)
    web: str | None = None                              # admin page title / server


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.I)


MODEL_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"^appletv|apple tv"), "media"),
    (_rx(r"^audioaccessory|homepod"), "speaker"),
    (_rx(r"^macbook"), "laptop"),
    (_rx(r"^(imac|macmini|macpro|mac studio)"), "computer"),
    (_rx(r"^mac\d+,\d+$"), "computer"),          # generic id of recent Macs: name may say MacBook
    (_rx(r"^iphone"), "phone"),
    (_rx(r"^ipad"), "tablet"),
    (_rx(r"^watch\d"), "wearable"),
    (_rx(r"google home|nest (mini|audio)|home mini|sonos|echo"), "speaker"),
    (_rx(r"nest hub"), "smart_home"),
    (_rx(r"chromecast|google tv streamer|shield|fire ?tv|roku"), "media"),
    (_rx(r"\b(tv|bravia|webos|tizen|vidaa)\b"), "tv"),
    (_rx(r"laserjet|officejet|deskjet|envy|pixma|ecotank|workforce|\bmfc-|\bhl-|\bdcp-|imageclass"), "printer"),
    (_rx(r"playstation|xbox|nintendo"), "console"),
    (_rx(r"diskstation|rackstation|\bds\d{3,4}\+?\b|qnap|\bts-\d{3}"), "nas"),
]

MDNS_RULES: list[tuple[str, str]] = [
    ("_ipp._tcp", "printer"), ("_ipps._tcp", "printer"), ("_printer._tcp", "printer"),
    ("_pdl-datastream._tcp", "printer"), ("_uscan._tcp", "printer"), ("_scanner._tcp", "printer"),
    ("_googlecast._tcp", "media"), ("_amzn-wplay._tcp", "media"), ("_mediaremotetv._tcp", "media"),
    ("_airplay._tcp", "media"),
    ("_sonos._tcp", "speaker"), ("_spotify-connect._tcp", "speaker"), ("_raop._tcp", "speaker"),
    ("_axis-video._tcp", "camera"), ("_onvif._tcp", "camera"),
    ("_hap._tcp", "smart_home"), ("_hue._tcp", "smart_home"), ("_shelly._tcp", "smart_home"),
    ("_matter._tcp", "smart_home"), ("_matterc._udp", "smart_home"),
    ("_esphomelib._tcp", "iot"), ("_arduino._tcp", "iot"),
    ("_adisk._tcp", "nas"), ("_zimaos._tcp", "nas"),
    ("_home-assistant._tcp", "server"),
    ("_apple-mobdev2._tcp", "phone"),
    ("_workstation._tcp", "computer"),
]

UPNP_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r":device:InternetGatewayDevice:"), "router"),
    (_rx(r":device:WLANAccessPointDevice:"), "access_point"),
    (_rx(r":device:ZonePlayer:"), "speaker"),
    (_rx(r":device:(DigitalSecurityCamera|NetworkCamera)"), "camera"),
    (_rx(r":device:Printer:"), "printer"),
    (_rx(r"samsung\.com:device:RemoteControlReceiver|:device:tvdevice"), "tv"),
    (_rx(r"roku-com:device:player"), "media"),
    (_rx(r":device:MediaRenderer:|dial-multiscreen-org:device:dial"), "media"),
    (_rx(r":device:MediaServer:"), "server"),
]

HOSTNAME_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"iphone"), "phone"),
    (_rx(r"ipad"), "tablet"),
    (_rx(r"macbook"), "laptop"),
    (_rx(r"^(imac|mac-?mini|mac-?studio|mac-?pro)\b"), "computer"),
    (_rx(r"apple-?watch|galaxy-?watch"), "wearable"),
    (_rx(r"^(android|galaxy|pixel|redmi|xiaomi|oneplus|moto|poco|oppo|vivo|huawei|honor)[-_ ]"), "phone"),
    (_rx(r"^desktop-[a-z0-9]{7}$"), "computer"),
    (_rx(r"^laptop-[a-z0-9]{7}$"), "laptop"),
    (_rx(r"^(hp|npi)[0-9a-f]{6}$|^brn[0-9a-f]{12}|^epson|^canon|^brother|printer|impresora"), "printer"),
    (_rx(r"^(shelly|sonoff|tasmota|tuya|wled|hue-?bridge|philips-hue)"), "smart_home"),
    (_rx(r"^(esp[_-]|esp32|esp8266|espressif)"), "iot"),
    (_rx(r"chromecast|^roku|fire-?tv|apple-?tv|shield"), "media"),
    (_rx(r"homepod|^sonos|^echo|alexa|google-?home|nest-?(mini|audio)"), "speaker"),
    (_rx(r"playstation|^ps[345]\b|xbox|nintendo"), "console"),
    (_rx(r"synology|diskstation|^ds\d{3,4}|qnap|truenas|unraid|^nas\b"), "nas"),
    (_rx(r"(^|[-_.])(cam|camera|ipcam|doorbell|camara)([-_.0-9]|$)"), "camera"),
    (_rx(r"(^|[-_])tv([-_0-9]|$)|smart-?tv|bravia|webostv|tizen|samsung-?tv"), "tv"),
    (_rx(r"router|gateway|fritz-?box|openwrt|^udm\b|^usg\b"), "router"),
    (_rx(r"^(uap|unifi-ap|access-?point|ap[-_])"), "access_point"),
    (_rx(r"raspberrypi|^rpi\b|^pi-?hole|server|^srv\b|^proxmox|^ubuntu|^debian"), "server"),
]

VENDOR_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"espressif"), "iot"),
    (_rx(r"hikvision|reolink|dahua|amcrest|axis communications|\bring\b|arlo|wyze|eufy|ezviz|imou"), "camera"),
    (_rx(r"\bsonos\b|\bbose\b"), "speaker"),
    (_rx(r"synology|qnap"), "nas"),
    (_rx(r"\broku\b"), "media"),
    (_rx(r"nintendo|sony interactive"), "console"),
    (_rx(r"ubiquiti"), "access_point"),
    (_rx(r"\bavm\b|fiberhome"), "router"),
    (_rx(r"signify|philips lighting|shelly|allterco|tuya|ecobee|nest labs|lifx"
         r"|intellirocks|govee|midea"), "smart_home"),
    (_rx(r"raspberry pi"), "server"),
    (_rx(r"brother industries|seiko epson|lexmark|kyocera|xerox"), "printer"),
    (_rx(r"vmware|parallels|xensource"), "vm"),
]


# What a device's own admin page says (title, login realm, Server header).
WEB_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"hikvision|dahua|reolink|amcrest|foscam|\bnvr\b|\bdvr\b|ip ?cam|network camera|webcam"
         r"|axis\b|imou|ezviz|tapo c\d|^web service\b"), "camera"),   # "WEB SERVICE": Dahua
    (_rx(r"printer|laserjet|officejet|deskjet|envy|pixma|imageclass|epson|brother|kyocera|lexmark"
         r"|xerox|ricoh|\bmfp\b"), "printer"),
    (_rx(r"synology|diskstation|qnap|qts\b|truenas|freenas|unraid|openmediavault|zimaos|casaos"
         r"|\bnas\b"), "nas"),
    (_rx(r"home assistant|proxmox|portainer|pi-hole|adguard|grafana|jellyfin|plex|cockpit|webmin"
         r"|homebridge|node-red|zigbee2mqtt"), "server"),
    (_rx(r"shelly|tasmota|esphome|wled|philips hue|hue bridge|sonoff|tuya"), "smart_home"),
    (_rx(r"omada|unifi|aruba|access point|\bap\d|ruckus|eap\d"), "access_point"),
    (_rx(r"managed switch|easy smart|smart switch|\bswitch\b|netgear gs\d|tl-sg"), "switch"),
    (_rx(r"router|gateway|openwrt|luci|archer|tl-wr|deco|mikrotik|routeros|asuswrt|fritz!?box"
         r"|netgear|linksys|livebox|\bont\b|gpon|\bonu\b|fiberhome|sagemcom|huawei hg|echolife"
         r"|zte|\bmodem\b|wireless|mesh"), "router"),
    (_rx(r"bravia|smart ?tv|webos tv|roku"), "tv"),
]


# Operating system heard over DHCP. Weakest evidence: an Android TV box also says
# "android-dhcp", so anything above (services, name, vendor) wins. Apple and
# Linux say nothing about the kind of device.
OS_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"^android"), "phone"),
    (_rx(r"^windows"), "computer"),
    (_rx(r"^playstation|^nintendo"), "console"),
]


# Evidence that many kinds of device share (a Mac, a console and a TV all offer
# Spotify Connect or AirPlay): a host name pattern, when there is one, wins.
WEAK_MDNS = {"_airplay._tcp", "_raop._tcp", "_spotify-connect._tcp", "_apple-mobdev2._tcp",
             "_workstation._tcp"}
WEAK_MODEL = re.compile(r"^mac\d+,\d+$", re.I)


@dataclass(frozen=True)
class Guess:
    category: str
    reason: str          # "<kind>:<evidence>", kind in model|mdns|upnp|hostname|vendor


def _first(rules, value: str | None) -> str | None:
    if not value:
        return None
    for rx, cat in rules:
        if rx.search(value):
            return cat
    return None


def _short_upnp(t: str) -> str:
    # urn:schemas-upnp-org:device:MediaRenderer:1 -> MediaRenderer
    parts = t.split(":")
    return parts[-2] if len(parts) >= 3 else t


def classify(ev: Evidence) -> Guess | None:
    byname = _first(HOSTNAME_RULES, ev.hostname)
    if (cat := _first(MODEL_RULES, ev.model)):
        if byname and WEAK_MODEL.match(ev.model or ""):
            return Guess(byname, f"hostname:{ev.hostname}")
        return Guess(cat, f"model:{ev.model}")
    present = set(ev.services)
    for stype, cat in MDNS_RULES:
        if stype in present:
            if byname and stype in WEAK_MDNS:
                return Guess(byname, f"hostname:{ev.hostname}")
            return Guess(cat, f"mdns:{stype}")
    if ev.upnp_type and (cat := _first(UPNP_RULES, ev.upnp_type)):
        if cat == "media":
            hint = " ".join(filter(None, (ev.manufacturer, ev.model, ev.hostname)))
            if _first([(_rx(r"\btv\b|samsung|lg electronics|bravia|hisense|tcl|vizio|philips tv"), "tv")], hint):
                cat = "tv"
        return Guess(cat, f"upnp:{_short_upnp(ev.upnp_type)}")
    if (cat := _first(WEB_RULES, ev.web)):
        return Guess(cat, f"web:{ev.web[:60]}")
    if (cat := _first(HOSTNAME_RULES, ev.hostname)):
        return Guess(cat, f"hostname:{ev.hostname}")
    if (cat := _first(VENDOR_RULES, ev.vendor)) or (cat := _first(VENDOR_RULES, ev.manufacturer)):
        return Guess(cat, f"vendor:{ev.vendor if _first(VENDOR_RULES, ev.vendor) else ev.manufacturer}")
    if (cat := _first(OS_RULES, ev.os)):
        return Guess(cat, f"os:{ev.os}")
    return None
