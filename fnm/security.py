"""Password hashing, sessions, CSRF tokens and login throttling."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import sqlite3

from .db import now

# scrypt parameters: N=2^15, r=8, p=1 -> ~32 MiB and ~100-250 ms on a Pi 3.
SCRYPT_N = 2 ** 15
SCRYPT_R = 8
SCRYPT_P = 1
_MAXMEM = 64 * 1024 * 1024

PASSWORD_MIN = 10
PASSWORD_MAX = 256


def hash_password(password: str, *, n: int = SCRYPT_N) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=SCRYPT_R, p=SCRYPT_P,
                        maxmem=_MAXMEM, dklen=32)
    b64 = lambda b: base64.b64encode(b).decode()
    return f"scrypt${n}${SCRYPT_R}${SCRYPT_P}${b64(salt)}${b64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, dk = stored.split("$")
        if algo != "scrypt":
            return False
        expected = base64.b64decode(dk)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n),
                             r=int(r), p=int(p), maxmem=_MAXMEM, dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, expected)


# A precomputed hash used to keep timing constant when the user doesn't exist.
_DUMMY_HASH: str | None = None


def dummy_verify(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password-for-timing")
    verify_password(password, _DUMMY_HASH)


def password_problems(password: str, username: str = "") -> list[str]:
    problems = []
    if len(password) < PASSWORD_MIN:
        problems.append("too_short")
    if len(password) > PASSWORD_MAX:
        problems.append("too_long")
    if username and username.lower() in password.lower():
        problems.append("contains_username")
    if password.lower() in {"password123", "contraseña123", "raspberry1", "1234567890", "qwertyuiop"}:
        problems.append("too_common")
    return problems


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn: sqlite3.Connection, user_id: int, hours: int, ip: str | None,
                   user_agent: str | None) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    ts = now()
    conn.execute(
        "INSERT INTO sessions(token_hash, user_id, csrf_token, created_at, expires_at,"
        " last_seen_at, ip, user_agent) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (_token_hash(token), user_id, csrf, ts, ts + hours * 3600, ts, ip,
         (user_agent or "")[:200]),
    )
    return token, csrf


def get_session(conn: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    if not token or len(token) > 128:
        return None
    row = conn.execute(
        "SELECT s.token_hash, s.user_id, s.csrf_token, s.expires_at, s.last_seen_at, u.username"
        " FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash=?",
        (_token_hash(token),),
    ).fetchone()
    if row is None or row["expires_at"] < now():
        return None
    # Touch at most once a minute to save SD writes.
    if now() - row["last_seen_at"] > 60:
        conn.execute("UPDATE sessions SET last_seen_at=? WHERE token_hash=?",
                     (now(), row["token_hash"]))
    return row


def delete_session(conn: sqlite3.Connection, token: str | None) -> None:
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))


def csrf_valid(session: sqlite3.Row, header_value: str | None) -> bool:
    return bool(header_value) and hmac.compare_digest(session["csrf_token"], header_value)


# ---- login throttling -----------------------------------------------------
WINDOW = 15 * 60
MAX_PER_IP = 10
MAX_PER_USER = 5


def login_blocked(conn: sqlite3.Connection, ip: str, username: str) -> bool:
    since = now() - WINDOW
    by_ip = conn.execute(
        "SELECT COUNT(*) FROM login_attempts WHERE ip=? AND ts>=?", (ip, since)
    ).fetchone()[0]
    by_user = conn.execute(
        "SELECT COUNT(*) FROM login_attempts WHERE username=? AND ts>=?",
        (username.lower(), since),
    ).fetchone()[0]
    return by_ip >= MAX_PER_IP or by_user >= MAX_PER_USER


def record_failure(conn: sqlite3.Connection, ip: str, username: str) -> None:
    conn.execute("INSERT INTO login_attempts(ts, ip, username) VALUES (?, ?, ?)",
                 (now(), ip, username.lower()[:64]))


def clear_failures(conn: sqlite3.Connection, ip: str, username: str) -> None:
    conn.execute("DELETE FROM login_attempts WHERE ip=? OR username=?", (ip, username.lower()))
