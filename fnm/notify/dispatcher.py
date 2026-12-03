"""Notification dispatcher and Telegram bot, run as background threads of fnm-web.

* Dispatcher: picks events with ``notified=0`` and sends them to enabled channels.
* Bot: long-polls Telegram for button presses and commands from authorised chats.
"""

from __future__ import annotations

import html
import json
import logging
import sqlite3
import threading
import time
from typing import Callable

from .. import devices as dev_ops
from .. import identify
from .. import merge as merge_ops
from .. import settings as settings_mod
from ..db import now
from ..secrets_store import SecretStore
from . import smtp
from .messages import device_label, fmt_ts, render, t
from .telegram import TelegramClient, TelegramError

log = logging.getLogger("fnm.notify")

SENT, SKIPPED = 1, 2
MAX_AGE = 3600          # events older than this are not sent (e.g. after an outage)
MAX_ATTEMPTS = 3
DEVICE_EVENTS = {"device_new", "device_offline", "device_returned", "ip_changed"}
# A new device waits this long (or until fnm-names has looked it up) so the alert
# can say what it is (name, services, web page) and, for a private MAC, whether it
# is a phone we already know under another MAC.
HOLD_NEW = 90
HOLD_RANDOM_MAC = HOLD_NEW          # former name, kept for callers


def should_notify(event: dict, device: dict | None, cfg: dict) -> bool:
    type_ = event["type"]
    if device is not None and device.get("notify") == "none":
        return False
    if device is not None and device.get("notify") == "all" and type_ in DEVICE_EVENTS:
        return True
    if type_ in ("backup_problem", "database_recovered"):
        return True     # losing data or backups is never something to opt out of silently
    if type_ not in cfg["notify_events"]:
        return False
    if type_ in ("device_offline", "device_returned"):
        rule = cfg["notify_offline_for"]
        if rule == "none":
            return False
        if rule == "approved" and (device is None or device.get("trust") != "approved"):
            return False
    return True


def device_buttons(device_id: int, lang: str, merge_into: int | None = None) -> list[list[dict]]:
    cb = lambda action: f"fnm:{action}:{device_id}"
    rows = [
        [{"text": t(lang, "btn_approve"), "callback_data": cb("a")},
         {"text": t(lang, "btn_suspicious"), "callback_data": cb("s")}],
        [{"text": t(lang, "btn_rename"), "callback_data": cb("r")},
         {"text": t(lang, "btn_details"), "callback_data": cb("d")},
         {"text": t(lang, "btn_ignore"), "callback_data": cb("i")}],
    ]
    if merge_into:
        rows.insert(0, [{"text": t(lang, "btn_merge"),
                         "callback_data": f"fnm:m:{device_id}:{merge_into}"}])
    return rows


def hold_new_device(event: dict, device: dict | None, ts: int, names_enabled: bool = True) -> bool:
    """True while a ``device_new`` should wait for fnm-names to look the device up.

    With name lookups off nothing would arrive, so only private MACs wait (the
    merge suggestion may still come from DHCP listening).
    """
    if event["type"] != "device_new" or not device:
        return False
    if not names_enabled and not device.get("is_random_mac"):
        return False
    checked = device.get("names_checked_at")
    return ts - event["ts"] < HOLD_NEW and (checked is None or checked < event["ts"])


def format_html(title: str, rows: list[tuple[str, str]], simulation: bool, lang: str) -> str:
    lines = [f"<b>{html.escape(title)}</b>"]
    if simulation:
        lines.append(f"<i>{html.escape(t(lang, 'simulation'))}</i>")
    for label, value in rows:
        v = html.escape(value)
        lines.append(f"{html.escape(label)}: <code>{v}</code>" if label else v)
    return "\n".join(lines)


def format_text(title: str, rows: list[tuple[str, str]], simulation: bool, lang: str) -> str:
    lines = [title, ""]
    if simulation:
        lines.insert(1, t(lang, "simulation"))
    lines += [f"{label}: {value}" if label else value for label, value in rows]
    lines += ["", "— Frostech Network Monitor"]
    return "\n".join(lines)


class Notifier:
    def __init__(self, conn_factory: Callable[[], sqlite3.Connection], secrets: SecretStore,
                 simulation: bool = False):
        self.conn_factory = conn_factory
        self.secrets = secrets
        self.simulation = simulation
        self._stop = threading.Event()
        self._attempts: dict[int, int] = {}
        self._pending_rename: dict[int, tuple[int, float]] = {}  # chat_id -> (device_id, expiry)
        self._offset = 0
        self._bot_state = ""
        self.last_error: dict[str, str | None] = {"telegram": None, "email": None}

    # ------------------------------------------------------------------ sending
    def _channels(self, cfg: dict) -> dict[str, bool]:
        status = self.secrets.status()
        return {
            "telegram": cfg["telegram_enabled"] and status["telegram_bot_token"]
            and bool(cfg["telegram_allowed_chat_ids"]),
            "email": cfg["email_enabled"] and bool(cfg["smtp_host"]) and bool(cfg["smtp_to"]),
        }

    def send_telegram(self, cfg: dict, text: str, buttons=None) -> None:
        client = TelegramClient(self.secrets.get("telegram_bot_token"))
        for chat_id in cfg["telegram_allowed_chat_ids"]:
            client.send(chat_id, text, buttons)

    def send_email(self, cfg: dict, subject: str, body: str) -> None:
        smtp.send(cfg, self.secrets.get("smtp_password"), subject, body)

    def send_test(self, channel: str) -> None:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        lang = cfg["language"]
        title, body = t(lang, "test"), t(lang, "test_body")
        if channel == "telegram":
            if not self.secrets.get("telegram_bot_token"):
                raise TelegramError("bot token not configured")
            if not cfg["telegram_allowed_chat_ids"]:
                raise TelegramError("no authorised chat IDs")
            self.send_telegram(cfg, format_html(title, [("", body)], self.simulation, lang))
        elif channel == "email":
            self.send_email(cfg, f"[FNM] {title}", format_text(title, [("", body)], self.simulation, lang))
        else:
            raise ValueError("unknown channel")

    def process_once(self) -> int:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        channels = self._channels(cfg)
        rows = conn.execute(
            "SELECT * FROM events WHERE notified=0 ORDER BY id LIMIT 25"
        ).fetchall()
        sent = 0
        for row in rows:
            event = dict(row)
            event["data"] = json.loads(event["data"] or "{}")
            device = dev_ops.get(conn, event["device_id"]) if event["device_id"] else None
            if hold_new_device(event, device, now(), cfg["names_enabled"]):
                continue
            if event["type"] == "device_new" and device:
                event["guess"] = identify.guess(conn, device)
            if event["type"] == "device_new" and device and device.get("is_random_mac"):
                cands = merge_ops.suggest(conn, device["id"])
                if len(cands) == 1 and cfg["merge_auto"] and cands[0]["source"] == device["id"]:
                    merge_ops.merge(conn, cands[0]["into"], device["id"], "system:auto-merge")
                    continue          # merge() marks the source's pending events as skipped
                if cands:
                    event["possibly"] = cands[0]
            if (not any(channels.values()) or now() - event["ts"] > MAX_AGE
                    or not should_notify(event, device, cfg)):
                conn.execute("UPDATE events SET notified=? WHERE id=?", (SKIPPED, event["id"]))
                continue
            lang = cfg["language"]
            title, info = render(event, device, lang)
            ok = False
            if channels["telegram"]:
                try:
                    into = event["possibly"]["into"] if event.get("possibly") else None
                    buttons = (device_buttons(device["id"], lang, into if into != device["id"] else None)
                               if device and event["type"] in DEVICE_EVENTS else None)
                    self.send_telegram(cfg, format_html(title, info, self.simulation, lang), buttons)
                    ok = True
                    self.last_error["telegram"] = None
                except TelegramError as exc:
                    self.last_error["telegram"] = str(exc)
                    log.warning("telegram send failed: %s", exc)
            if channels["email"]:
                try:
                    label = device_label(device, lang) if device else ""
                    subject = f"[FNM] {title}" + (f" · {label}" if label else "")
                    self.send_email(cfg, subject, format_text(title, info, self.simulation, lang))
                    ok = True
                    self.last_error["email"] = None
                except smtp.EmailError as exc:
                    self.last_error["email"] = str(exc)
                    log.warning("email send failed: %s", exc)
            if ok:
                conn.execute("UPDATE events SET notified=? WHERE id=?", (SENT, event["id"]))
                sent += 1
            else:
                n = self._attempts.get(event["id"], 0) + 1
                self._attempts[event["id"]] = n
                if n >= MAX_ATTEMPTS:
                    conn.execute("UPDATE events SET notified=? WHERE id=?", (SKIPPED, event["id"]))
                    self._attempts.pop(event["id"], None)
                break  # back off: likely no connectivity
        return sent

    # ------------------------------------------------------------------ bot
    def _authorised(self, cfg: dict, user_id: int | None, chat_id: int | None) -> bool:
        allowed = set(cfg["telegram_allowed_chat_ids"])
        return user_id in allowed or chat_id in allowed

    def handle_update(self, client: TelegramClient, update: dict) -> None:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        lang = cfg["language"]
        if "callback_query" in update:
            cq = update["callback_query"]
            user_id = cq.get("from", {}).get("id")
            msg = cq.get("message") or {}
            chat_id = msg.get("chat", {}).get("id")
            if not self._authorised(cfg, user_id, chat_id):
                client.call("answerCallbackQuery", {"callback_query_id": cq["id"],
                                                    "text": t(lang, "unauthorized")})
                return
            parts = str(cq.get("data", "")).split(":")
            if (len(parts) not in (3, 4) or parts[0] != "fnm" or not all(p.isdigit() for p in parts[2:])
                    or (len(parts) == 4) != (parts[1] == "m")):
                return
            action, device_id = parts[1], int(parts[2])
            actor = f"telegram:{user_id}"
            reply = ""
            if action == "m":
                try:
                    merged = merge_ops.merge(conn, int(parts[3]), device_id, actor)
                    reply = t(lang, "merged_ok", name=device_label(merged, lang))
                except merge_ops.MergeError:
                    reply = t(lang, "merge_failed")
            elif action == "a":
                reply = t(lang, "approved_ok") if dev_ops.set_trust(conn, device_id, "approved", actor) else t(lang, "not_found")
            elif action == "s":
                reply = t(lang, "suspicious_ok") if dev_ops.set_trust(conn, device_id, "suspicious", actor) else t(lang, "not_found")
            elif action == "d":
                dev = dev_ops.get(conn, device_id)
                if dev:
                    rows = [
                        (t(lang, "name"), device_label(dev, lang)), (t(lang, "ip"), dev["ip"] or "—"),
                        (t(lang, "mac"), dev["mac"]), (t(lang, "vendor"), dev["vendor"] or "—"),
                        (t(lang, "category"), dev["category"]), (t(lang, "owner"), dev["owner"] or "—"),
                        (t(lang, "trust"), t(lang, dev["trust"])),
                        (t(lang, "first_seen"), fmt_ts(dev["first_seen"])),
                        (t(lang, "last_seen"), fmt_ts(dev["last_seen"])),
                    ]
                    client.send(chat_id, format_html(f"#{dev['id']}", rows, self.simulation, lang))
                else:
                    reply = t(lang, "not_found")
            elif action == "r":
                if dev_ops.get(conn, device_id):
                    self._pending_rename[chat_id] = (device_id, time.time() + 300)
                    client.send(chat_id, html.escape(t(lang, "rename_prompt", id=device_id)),
                                reply_markup={"force_reply": True})
                else:
                    reply = t(lang, "not_found")
            elif action == "i":
                reply = t(lang, "ignored")
            if action in ("a", "s", "i", "m") and msg.get("message_id"):
                try:
                    client.call("editMessageReplyMarkup", {"chat_id": chat_id,
                                "message_id": msg["message_id"], "reply_markup": {"inline_keyboard": []}})
                except TelegramError:
                    pass
            client.call("answerCallbackQuery", {"callback_query_id": cq["id"], "text": reply[:190]})
            return

        msg = update.get("message") or {}
        chat_id = msg.get("chat", {}).get("id")
        user_id = msg.get("from", {}).get("id")
        text = (msg.get("text") or "").strip()
        if not chat_id or not text:
            return
        if not self._authorised(cfg, user_id, chat_id):
            if text.startswith("/start") and msg.get("chat", {}).get("type") == "private":
                client.send(chat_id, t(lang, "your_chat_id", id=int(chat_id)))
            return
        pending = self._pending_rename.get(chat_id)
        if pending and not text.startswith("/"):
            device_id, expiry = pending
            self._pending_rename.pop(chat_id, None)
            if time.time() <= expiry:
                name = text[:64]
                dev = dev_ops.update(conn, device_id, {"name": name}, f"telegram:{user_id}")
                client.send(chat_id, html.escape(t(lang, "renamed_ok", name=name) if dev else t(lang, "not_found")))
            return
        if text.startswith("/status"):
            s = dev_ops.summary(conn)
            last = conn.execute("SELECT last_ok_at FROM scanner_state WHERE id=1").fetchone()
            client.send(chat_id, html.escape(t(lang, "status", last=fmt_ts(last[0] if last else None), **{
                k: s[k] for k in ("total", "online", "pending", "suspicious")})))
        elif text.startswith("/pending"):
            rows = conn.execute(
                "SELECT * FROM devices WHERE trust='pending' ORDER BY first_seen DESC LIMIT 10"
            ).fetchall()
            if not rows:
                client.send(chat_id, html.escape(t(lang, "pending_none")))
            else:
                client.send(chat_id, html.escape(t(lang, "pending_list", n=len(rows))))
                for r in rows:
                    d = dict(r)
                    client.send(chat_id, format_html(device_label(d, lang),
                                [(t(lang, "ip"), d["ip"] or "—"), (t(lang, "mac"), d["mac"])],
                                self.simulation, lang), device_buttons(d["id"], lang))
        elif text.startswith("/start"):
            client.send(chat_id, t(lang, "your_chat_id", id=int(chat_id)) + "\n" + t(lang, "help"))
        elif text.startswith("/help"):
            client.send(chat_id, t(lang, "help"))

    def poll_once(self, timeout: int = 25) -> None:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        token = self.secrets.get("telegram_bot_token")
        state = ("disabled" if not cfg["telegram_enabled"] else "no_token" if not token
                 else "no_chats" if not cfg["telegram_allowed_chat_ids"] else "active")
        if state != self._bot_state:
            log.info("telegram bot: %s", state)
            self._bot_state = state
        if state in ("disabled", "no_token"):
            self._stop.wait(10)
            return
        client = TelegramClient(token)
        updates = client.call("getUpdates", {"offset": self._offset, "timeout": timeout,
                                             "allowed_updates": ["message", "callback_query"]},
                              timeout=timeout + 10)
        for upd in updates:  # type: ignore[union-attr]
            self._offset = max(self._offset, int(upd["update_id"]) + 1)
            try:
                self.handle_update(client, upd)
            except (TelegramError, sqlite3.Error, KeyError, ValueError) as exc:
                log.warning("telegram update failed: %s", exc)

    # ------------------------------------------------------------------ threads
    def start(self) -> None:
        threading.Thread(target=self._dispatch_loop, name="fnm-dispatch", daemon=True).start()
        threading.Thread(target=self._bot_loop, name="fnm-telegram", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _dispatch_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.process_once()
            except Exception:  # keep the thread alive no matter what
                log.exception("dispatcher error")
            self._stop.wait(5)

    def _bot_loop(self) -> None:
        backoff = 5
        while not self._stop.is_set():
            try:
                self.poll_once()
                backoff = 5
            except TelegramError as exc:
                self.last_error["telegram"] = str(exc)
                log.warning("telegram polling: %s", exc)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 300)
            except Exception:
                log.exception("telegram bot error")
                self._stop.wait(30)
