from fnm import settings
from fnm.arpscan import Host
from fnm.db import connect
from fnm.engine import apply_scan
from fnm.notify import dispatcher
from fnm.notify.telegram import TelegramClient
from fnm.secrets_store import SecretStore

TOKEN = "123456789:" + "B" * 35


class FakeClient:
    def __init__(self):
        self.sent, self.calls = [], []

    def send(self, chat_id, text, buttons=None, reply_markup=None):
        self.sent.append((chat_id, text, buttons, reply_markup))

    def call(self, method, payload=None, timeout=20):
        self.calls.append((method, payload))
        return {}


def make(cfg):
    conn = connect(cfg.db_path)
    from fnm.db import init_db
    init_db(conn)
    secrets = SecretStore(cfg.secrets_path)
    n = dispatcher.Notifier(lambda: conn, secrets)
    return conn, secrets, n


def test_no_channels_marks_skipped(cfg):
    conn, _, n = make(cfg)
    apply_scan(conn, [Host("10.0.0.1", "00:00:00:00:00:01", None)])
    n.process_once()
    assert conn.execute("SELECT COUNT(*) FROM events WHERE notified=0").fetchone()[0] == 0


def test_dispatch_with_buttons(cfg, monkeypatch):
    conn, secrets, n = make(cfg)
    secrets.set("telegram_bot_token", TOKEN)
    settings.update(conn, {"telegram_enabled": True, "telegram_allowed_chat_ids": [42]})
    sent = []
    monkeypatch.setattr(n, "send_telegram", lambda cfg, text, buttons=None: sent.append((text, buttons)))
    apply_scan(conn, [Host("10.0.0.1", "00:00:00:00:00:01", None)])          # baseline
    apply_scan(conn, [Host("10.0.0.1", "00:00:00:00:00:01", None),
                      Host("10.0.0.2", "00:00:00:00:00:02", "<b>evil</b>")])  # new device
    n.process_once()
    assert len(sent) == 1  # baseline summary; the new device waits for fnm-names
    conn.execute("UPDATE devices SET names_checked_at=strftime('%s','now')+1")
    n.process_once()
    assert len(sent) == 2
    text, buttons = sent[1]
    assert "&lt;b&gt;evil" in text
    assert buttons and buttons[0][0]["callback_data"].startswith("fnm:a:")


def test_should_notify_rules(cfg):
    conn, _, _ = make(cfg)
    c = settings.get_all(conn)
    assert dispatcher.should_notify({"type": "device_new"}, {"notify": "default"}, c)
    assert not dispatcher.should_notify({"type": "device_new"}, {"notify": "none"}, c)
    assert not dispatcher.should_notify({"type": "device_offline"}, {"notify": "default", "trust": "approved"}, c)
    assert dispatcher.should_notify({"type": "device_offline"}, {"notify": "all", "trust": "pending"}, c)


def test_callback_requires_authorised_user(cfg):
    conn, _, n = make(cfg)
    settings.update(conn, {"telegram_allowed_chat_ids": [42]})
    apply_scan(conn, [Host("10.0.0.1", "00:00:00:00:00:01", None)])
    client = FakeClient()
    upd = {"callback_query": {"id": "x", "from": {"id": 999}, "data": "fnm:a:1",
                              "message": {"chat": {"id": 999}, "message_id": 5}}}
    n.handle_update(client, upd)
    assert conn.execute("SELECT trust FROM devices WHERE id=1").fetchone()[0] == "pending"
    upd["callback_query"]["from"]["id"] = 42
    n.handle_update(client, upd)
    assert conn.execute("SELECT trust FROM devices WHERE id=1").fetchone()[0] == "approved"


def test_rename_flow(cfg):
    conn, _, n = make(cfg)
    settings.update(conn, {"telegram_allowed_chat_ids": [42]})
    apply_scan(conn, [Host("10.0.0.1", "00:00:00:00:00:01", None)])
    client = FakeClient()
    n.handle_update(client, {"callback_query": {"id": "x", "from": {"id": 42}, "data": "fnm:r:1",
                                                "message": {"chat": {"id": 42}, "message_id": 5}}})
    n.handle_update(client, {"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42},
                                         "text": "Living room TV"}})
    assert conn.execute("SELECT name FROM devices WHERE id=1").fetchone()[0] == "Living room TV"


def test_token_is_redacted_in_errors():
    c = TelegramClient(TOKEN)
    assert TOKEN not in c._sanitize(f"failed https://api.telegram.org/bot{TOKEN}/getMe")


def test_create_connection_prefers_ipv4(monkeypatch):
    import socket
    from fnm.notify import net
    tried = []

    class FakeSock:
        def __init__(self, fam, *a):
            self.fam = fam
        def settimeout(self, t): pass
        def bind(self, a): pass
        def connect(self, addr):
            tried.append(self.fam)
            if self.fam == socket.AF_INET6:
                raise TimeoutError("v6 dead")
        def close(self): pass

    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", 443, 0, 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))])
    monkeypatch.setattr(socket, "socket", FakeSock)
    s = net.create_connection("api.telegram.org", 443, 30)
    assert s.fam == socket.AF_INET and tried == [socket.AF_INET]
