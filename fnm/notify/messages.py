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
        "test": "🧪 Notificación de prueba",
        "test_body": "Si lees esto, la integración funciona correctamente.",
        "baseline_body": "Se registraron {n} dispositivos en el primer escaneo. Revísalos en «Pendientes de revisión».",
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
    },
    "en": {
        "device_new": "🆕 New device detected",
        "device_offline": "📴 Device not detected",
        "device_returned": "📶 Device detected again",
        "ip_changed": "🔁 IP address changed",
        "scan_error": "⚠️ Scan error",
        "baseline_completed": "✅ Baseline created",
        "service_started": "▶️ Service started",
        "test": "🧪 Test notification",
        "test_body": "If you can read this, the integration works.",
        "baseline_body": "{n} devices were registered in the first scan. Review them under “Pending review”.",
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
    },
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
    if event.get("possibly"):
        rows.append((t(lang, "possibly"), device_label(event["possibly"], lang)))
    if type_ == "ip_changed":
        rows.append((t(lang, "old_ip"), str(data.get("old_ip", "—"))))
        rows.append((t(lang, "new_ip"), str(data.get("new_ip", "—"))))
    return title, rows
