"""Notification texts in Spanish and English."""

from __future__ import annotations

import json
from datetime import datetime, timezone

T = {
    "es": {
        "device_new": "🆕 Nuevo dispositivo detectado",
        "device_offline": "📴 Dispositivo no detectado",
        "device_returned": "📶 Dispositivo detectado de nuevo",
        "ip_changed": "🔁 Cambio de dirección IP",
        "scan_error": "⚠️ Error de escaneo",
        "baseline_completed": "✅ Línea base creada",
        "service_started": "▶️ Servicio iniciado",
        "backup_problem": "💾 Problema con los respaldos",
        "database_recovered": "🛟 Datos recuperados de un respaldo",
        "database_recovered_body": "Los datos de FNM estaban dañados y se recuperaron del respaldo de {when}. Lo que pasó después de esa hora no está.",
        "backup_failed": "El último respaldo falló.",
        "backup_stale": "No se ha hecho ningún respaldo desde {when}.",
        "backup_none_yet": "Todavía no se ha hecho ningún respaldo.",
        "backup_copy_stale": "Ningún equipo ha copiado los respaldos desde {when}. Revisa la app del NAS.",
        "backup_hint": "Detalles en Ajustes › Respaldos.",
        "test": "🧪 Notificación de prueba",
        "test_body": "Si lees esto, la integración funciona correctamente.",
        "baseline_body": "Se registraron {n} dispositivos en el primer escaneo. Revísalos en «Identificar».",
        "name": "Nombre", "ip": "IP", "mac": "MAC", "vendor": "Fabricante", "trust": "Confianza",
        "first_seen": "Primera detección", "last_seen": "Última detección", "category": "Categoría",
        "owner": "Propietario", "random_mac": "MAC privada/aleatoria", "old_ip": "IP anterior",
        "new_ip": "IP nueva", "error": "Error", "unknown": "Desconocido",
        "pending": "Pendiente", "approved": "Aprobado", "suspicious": "Sospechoso",
        "btn_approve": "✅ Aprobar", "btn_suspicious": "🚩 Sospechoso", "btn_rename": "✏️ Renombrar",
        "btn_details": "ℹ️ Detalles", "btn_ignore": "🙈 Ignorar",
        "approved_ok": "Dispositivo aprobado.", "suspicious_ok": "Marcado como sospechoso.",
        "rename_prompt": "Envía el nuevo nombre para el dispositivo #{id} (máx. 64 caracteres).",
        "renamed_ok": "Renombrado a «{name}».", "ignored": "Notificación ignorada.",
        "not_found": "El dispositivo ya no existe.", "unauthorized": "No autorizado.",
        "your_chat_id": "Tu chat ID es <code>{id}</code>. Añádelo en Ajustes → Notificaciones → Telegram para autorizar este chat.",
        "help": "Comandos: /status, /pending, /help",
        "status": "Dispositivos: {total} · En línea: {online} · Pendientes: {pending} · Sospechosos: {suspicious}\nÚltimo escaneo correcto: {last}",
        "pending_none": "No hay dispositivos pendientes de revisión.",
        "pending_list": "Pendientes de revisión ({n}):",
        "simulation": "[SIMULACIÓN · datos ficticios]",
        "possibly": "Posiblemente es", "btn_merge": "🔗 Fusionar",
        "merged_ok": "Fusionado con «{name}».", "merge_failed": "No se pudo fusionar.",
        "model": "Modelo", "os": "Sistema",
        "probably": "Probablemente", "why": "Por qué",
        "conf_high": "seguro", "conf_medium": "probable", "conf_low": "pista",
        "guess_private": "un móvil, tableta u ordenador (usa MAC privada)",
        "guess_none": "no lo sé: no anuncia nombre ni servicios",
        "by_model": "por el modelo «{value}»", "by_mdns": "porque anuncia {value}",
        "by_upnp": "por su tipo UPnP ({value})", "by_hostname": "por el nombre «{value}»",
        "by_vendor": "por el fabricante «{value}»", "by_os": "porque su sistema es {value}",
        "by_web": "por su página web «{value}»", "by_user": "categoría elegida por ti",
        "find_hint": "Si no sabes cuál es, usa «Buscar desconectando» en Identificar.",
    },
    "en": {
        "device_new": "🆕 New device detected",
        "device_offline": "📴 Device not detected",
        "device_returned": "📶 Device detected again",
        "ip_changed": "🔁 IP address changed",
        "scan_error": "⚠️ Scan error",
        "baseline_completed": "✅ Baseline created",
        "service_started": "▶️ Service started",
        "backup_problem": "💾 Backup problem",
        "database_recovered": "🛟 Data recovered from a backup",
        "database_recovered_body": "FNM's data was damaged and has been recovered from the backup of {when}. Anything after that time is missing.",
        "backup_failed": "The last backup failed.",
        "backup_stale": "No backup has been made since {when}.",
        "backup_none_yet": "No backup has been made yet.",
        "backup_copy_stale": "No machine has copied the backups since {when}. Check the app on the NAS.",
        "backup_hint": "Details in Settings › Backups.",
        "test": "🧪 Test notification",
        "test_body": "If you can read this, the integration works.",
        "baseline_body": "{n} devices were registered in the first scan. Review them under “Identify”.",
        "name": "Name", "ip": "IP", "mac": "MAC", "vendor": "Vendor", "trust": "Trust",
        "first_seen": "First seen", "last_seen": "Last seen", "category": "Category",
        "owner": "Owner", "random_mac": "Private/random MAC", "old_ip": "Old IP",
        "new_ip": "New IP", "error": "Error", "unknown": "Unknown",
        "pending": "Pending", "approved": "Approved", "suspicious": "Suspicious",
        "btn_approve": "✅ Approve", "btn_suspicious": "🚩 Suspicious", "btn_rename": "✏️ Rename",
        "btn_details": "ℹ️ Details", "btn_ignore": "🙈 Ignore",
        "approved_ok": "Device approved.", "suspicious_ok": "Marked as suspicious.",
        "rename_prompt": "Send the new name for device #{id} (max 64 characters).",
        "renamed_ok": "Renamed to “{name}”.", "ignored": "Notification ignored.",
        "not_found": "The device no longer exists.", "unauthorized": "Not authorized.",
        "your_chat_id": "Your chat ID is <code>{id}</code>. Add it in Settings → Notifications → Telegram to authorise this chat.",
        "help": "Commands: /status, /pending, /help",
        "status": "Devices: {total} · Online: {online} · Pending: {pending} · Suspicious: {suspicious}\nLast successful scan: {last}",
        "pending_none": "No devices pending review.",
        "pending_list": "Pending review ({n}):",
        "simulation": "[SIMULATION · fictitious data]",
        "possibly": "Possibly", "btn_merge": "🔗 Merge",
        "merged_ok": "Merged into “{name}”.", "merge_failed": "Could not merge.",
        "model": "Model", "os": "System",
        "probably": "Probably", "why": "Why",
        "conf_high": "sure", "conf_medium": "likely", "conf_low": "hint",
        "guess_private": "a phone, tablet or laptop (it uses a private MAC)",
        "guess_none": "not sure: it announces no name or services",
        "by_model": "from its model “{value}”", "by_mdns": "because it announces {value}",
        "by_upnp": "from its UPnP type ({value})", "by_hostname": "from its name “{value}”",
        "by_vendor": "from its vendor “{value}”", "by_os": "because it runs {value}",
        "by_web": "from its web page “{value}”", "by_user": "category chosen by you",
        "find_hint": "Not sure which one it is? Use “Find by unplugging” under Identify.",
    },
}


CATEGORIES = {
    "es": {"router": "router", "access_point": "punto de acceso", "switch": "switch", "server": "servidor",
           "nas": "NAS", "computer": "ordenador", "laptop": "portátil", "phone": "teléfono",
           "tablet": "tableta", "tv": "televisión", "media": "reproductor multimedia", "console": "consola",
           "printer": "impresora", "camera": "cámara", "iot": "dispositivo IoT", "smart_home": "domótica",
           "speaker": "altavoz", "wearable": "wearable", "vm": "máquina virtual", "other": "otro"},
    "en": {"router": "router", "access_point": "access point", "switch": "switch", "server": "server",
           "nas": "NAS", "computer": "computer", "laptop": "laptop", "phone": "phone",
           "tablet": "tablet", "tv": "TV", "media": "media player", "console": "console",
           "printer": "printer", "camera": "camera", "iot": "IoT device", "smart_home": "smart home",
           "speaker": "speaker", "wearable": "wearable", "vm": "virtual machine", "other": "other"},
}

# Friendly names for the services that classify devices (product names: not translated).
SERVICES = {
    "_ipp._tcp": "IPP", "_ipps._tcp": "IPPS", "_printer._tcp": "LPD", "_pdl-datastream._tcp": "RAW 9100",
    "_uscan._tcp": "eSCL", "_scanner._tcp": "Scanner", "_googlecast._tcp": "Google Cast",
    "_amzn-wplay._tcp": "Fire TV", "_mediaremotetv._tcp": "Apple TV Remote", "_airplay._tcp": "AirPlay",
    "_sonos._tcp": "Sonos", "_spotify-connect._tcp": "Spotify Connect", "_raop._tcp": "AirPlay Audio",
    "_axis-video._tcp": "Axis Video", "_onvif._tcp": "ONVIF", "_hap._tcp": "HomeKit", "_hue._tcp": "Philips Hue",
    "_shelly._tcp": "Shelly", "_matter._tcp": "Matter", "_matterc._udp": "Matter", "_esphomelib._tcp": "ESPHome",
    "_arduino._tcp": "Arduino", "_adisk._tcp": "Time Machine", "_zimaos._tcp": "ZimaOS",
    "_home-assistant._tcp": "Home Assistant", "_apple-mobdev2._tcp": "Apple Sync", "_workstation._tcp": "Workstation",
}


def t(lang: str, key: str, **kw) -> str:
    s = T.get(lang, T["en"]).get(key) or T["en"].get(key, key)
    return s.format(**kw) if kw else s


def fmt_ts(ts: int | None) -> str:
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def device_label(dev: dict | None, lang: str) -> str:
    if not dev:
        return t(lang, "unknown")
    web = dev.get("web_title")
    if web and web.lower() == "web service":      # Dahua's title: the vendor says more
        web = None
    return (dev.get("name") or dev.get("hostname") or web or dev.get("vendor")
            or dev.get("mac") or t(lang, "unknown"))


def guess_rows(guess: dict | None, lang: str, shown_vendor: str | None = None) -> list[tuple[str, str]]:
    """«Probablemente: teléfono · Apple (seguro)» and «Por qué: …» for a new device.

    The brand is left out when the alert already shows it as the vendor.
    """
    if not guess:
        return []
    cats = CATEGORIES.get(lang, CATEGORIES["en"])
    if guess.get("category") and guess["category"] != "unknown":
        what = cats.get(guess["category"], guess["category"])
        if guess.get("brand") and guess["brand"] != shown_vendor:
            what += f" · {guess['brand']}"
        conf = guess.get("confidence")
        if conf in ("high", "medium", "low"):
            what += f" ({t(lang, 'conf_' + conf)})"
        kind, value = guess.get("kind"), guess.get("value") or ""
        if kind == "mdns":
            value = SERVICES.get(value, value)
        elif kind == "upnp":
            value = value.split(":")[-2] if value.count(":") >= 2 else value
        why = t(lang, "by_" + kind, value=value) if kind and ("by_" + kind) in T["en"] else ""
        return [(t(lang, "probably"), what)] + ([(t(lang, "why"), why)] if why else [])
    if guess.get("kind") == "private_mac":
        return [(t(lang, "probably"), t(lang, "guess_private")), ("", t(lang, "find_hint"))]
    what = f"{guess['brand']} · " if guess.get("brand") and guess["brand"] != shown_vendor else ""
    return [(t(lang, "probably"), what + t(lang, "guess_none")), ("", t(lang, "find_hint"))]


def render(event: dict, device: dict | None, lang: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (title, [(label, value), ...]). Values are plain text (caller escapes)."""
    data = event.get("data") or {}
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            data = {}
    type_ = event["type"]
    title = t(lang, type_) if type_ in T["en"] else type_
    rows: list[tuple[str, str]] = []
    if type_ == "baseline_completed":
        rows.append(("", t(lang, "baseline_body", n=data.get("devices", 0))))
    elif type_ == "scan_error":
        rows.append((t(lang, "error"), str(data.get("error", ""))))
    elif type_ == "backup_problem":
        reason = data.get("reason")
        if reason == "failed":
            rows.append(("", t(lang, "backup_failed")))
            rows.append((t(lang, "error"), str(data.get("error", ""))))
        elif reason == "copy_stale":
            rows.append(("", t(lang, "backup_copy_stale", when=fmt_ts(data.get("copied_at")))))
        elif data.get("last_ok_at"):
            rows.append(("", t(lang, "backup_stale", when=fmt_ts(data.get("last_ok_at")))))
        else:
            rows.append(("", t(lang, "backup_none_yet")))
        rows.append(("", t(lang, "backup_hint")))
    elif type_ == "database_recovered":
        rows.append(("", t(lang, "database_recovered_body", when=fmt_ts(data.get("backup_at")))))
    if device:
        rows += [
            (t(lang, "name"), device_label(device, lang)),
            (t(lang, "ip"), device.get("ip") or "—"),
            (t(lang, "mac"), device.get("mac") or "—"),
            (t(lang, "vendor"), device.get("vendor") or t(lang, "unknown")),
            (t(lang, "trust"), t(lang, device.get("trust", "pending"))),
        ]
        if device.get("model"):
            rows.insert(4, (t(lang, "model"), device["model"]))
        if device.get("os"):
            rows.insert(4, (t(lang, "os"), device["os"]))
        if device.get("is_random_mac"):
            rows.append((t(lang, "random_mac"), "✓"))
    if type_ == "device_new" and event.get("guess"):
        rows[1:1] = guess_rows(event["guess"], lang, device.get("vendor") if device else None)      # right after the name
    if event.get("possibly"):
        rows.append((t(lang, "possibly"), device_label(event["possibly"], lang)))
    if type_ == "ip_changed":
        rows.append((t(lang, "old_ip"), str(data.get("old_ip", "—"))))
        rows.append((t(lang, "new_ip"), str(data.get("new_ip", "—"))))
    return title, rows
