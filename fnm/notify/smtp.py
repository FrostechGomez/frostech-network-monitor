"""SMTP e-mail channel (stdlib only)."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from .net import create_connection

TIMEOUT = 20


class EmailError(RuntimeError):
    pass


class _SMTP(smtplib.SMTP):
    def _get_socket(self, host, port, timeout):
        return create_connection(host, port, timeout, self.source_address)


class _SMTP_SSL(smtplib.SMTP_SSL):
    def _get_socket(self, host, port, timeout):
        sock = create_connection(host, port, timeout, self.source_address)
        return self.context.wrap_socket(sock, server_hostname=self._host)


def send(cfg: dict, password: str, subject: str, body: str) -> None:
    host = cfg.get("smtp_host")
    recipients = [r.strip() for r in (cfg.get("smtp_to") or "").split(",") if r.strip()]
    sender = cfg.get("smtp_from") or cfg.get("smtp_username")
    if not host or not recipients or not sender:
        raise EmailError("SMTP is not fully configured (host, from, to)")
    msg = EmailMessage()
    msg["Subject"] = subject[:200]
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.set_content(body)
    ctx = ssl.create_default_context()
    port = int(cfg.get("smtp_port") or 587)
    security = cfg.get("smtp_security", "starttls")
    try:
        if security == "ssl":
            server: smtplib.SMTP = _SMTP_SSL(host, port, timeout=TIMEOUT, context=ctx)
        else:
            server = _SMTP(host, port, timeout=TIMEOUT)
        with server:
            server.ehlo()
            if security == "starttls":
                server.starttls(context=ctx)
                server.ehlo()
            if cfg.get("smtp_username"):
                server.login(cfg["smtp_username"], password)
            server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        # Never include credentials; smtplib errors don't contain the password.
        raise EmailError(f"{type(exc).__name__}: {str(exc)[:160]}") from None
