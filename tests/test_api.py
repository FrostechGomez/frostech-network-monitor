import pytest
from fastapi.testclient import TestClient

from fnm import security
from fnm.arpscan import Host
from fnm.db import connect
from fnm.engine import apply_scan
from fnm.web.app import create_app

PASSWORD = "a-very-good-passphrase"


@pytest.fixture(autouse=True)
def fast_hash(monkeypatch):
    monkeypatch.setattr(security, "SCRYPT_N", 2 ** 12)


@pytest.fixture
def client(cfg):
    app = create_app(cfg, start_background=False)
    with TestClient(app) as c:
        yield c


def do_setup(client, cfg):
    code = cfg.setup_code_path.read_text().strip()
    r = client.post("/api/setup", json={"setup_code": code, "username": "frost", "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return r


def test_setup_requires_code(client, cfg):
    assert client.get("/api/health").json()["setup_required"] is True
    r = client.post("/api/setup", json={"setup_code": "WRONG000", "username": "frost", "password": PASSWORD})
    assert r.status_code == 403
    do_setup(client, cfg)
    assert not cfg.setup_code_path.exists()
    r = client.post("/api/setup", json={"setup_code": "X" * 8, "username": "x2x", "password": PASSWORD})
    assert r.status_code == 409


def test_setup_rejects_weak_password(client, cfg):
    code = cfg.setup_code_path.read_text().strip()
    r = client.post("/api/setup", json={"setup_code": code, "username": "frost", "password": "short"})
    assert r.status_code == 422


def test_auth_required(client):
    for path in ("/api/overview", "/api/devices", "/api/events", "/api/settings"):
        assert client.get(path).status_code == 401


def test_login_logout_and_csrf(client, cfg):
    do_setup(client, cfg)
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token")
    assert client.post("/api/auth/login", json={"username": "frost", "password": "nope"}).status_code == 401
    r = client.post("/api/auth/login", json={"username": "frost", "password": PASSWORD})
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    # unsafe method without CSRF header is rejected
    assert client.post("/api/scans").status_code == 403
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    assert client.post("/api/scans").status_code == 202
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/overview").status_code == 401


def test_login_rate_limit(client, cfg):
    do_setup(client, cfg)
    for _ in range(security.MAX_PER_USER):
        client.post("/api/auth/login", json={"username": "frost", "password": "bad"})
    r = client.post("/api/auth/login", json={"username": "frost", "password": PASSWORD})
    assert r.status_code == 429


def test_devices_flow(client, cfg):
    do_setup(client, cfg)
    conn = connect(cfg.db_path)
    apply_scan(conn, [Host("192.168.1.2", "00:11:22:33:44:55", "ACME"),
                      Host("192.168.1.10", "00:11:22:33:44:66", None)])
    r = client.get("/api/devices", params={"sort": "ip", "order": "asc"})
    items = r.json()["items"]
    assert [d["ip"] for d in items] == ["192.168.1.2", "192.168.1.10"]
    dev_id = items[0]["id"]
    r = client.patch(f"/api/devices/{dev_id}", json={"name": "=HYPERLINK(\"x\")", "category": "server",
                                                     "trust": "approved"})
    assert r.status_code == 200 and r.json()["trust"] == "approved"
    assert client.patch(f"/api/devices/{dev_id}", json={"category": "spaceship"}).status_code == 422
    detail = client.get(f"/api/devices/{dev_id}").json()
    assert {e["type"] for e in detail["events"]} >= {"trust_changed", "device_updated"}
    assert client.get("/api/devices", params={"q": "acme"}).json()["total"] == 1
    assert client.get("/api/devices", params={"q": "%"}).json()["total"] == 0
    assert client.get("/api/devices", params={"sort": "id; DROP TABLE"}).status_code == 422
    csv_body = client.get("/api/devices/export", params={"format": "csv"}).text
    assert "'=HYPERLINK" in csv_body
    assert client.get("/api/devices/export", params={"format": "json"}).json()["devices"]
    ov = client.get("/api/overview").json()
    assert ov["summary"]["total"] == 2 and ov["summary"]["approved"] == 1
    act = client.get("/api/stats/activity", params={"range": "7d"}).json()
    assert len(act["buckets"]) == len(act["online"])
    assert client.delete(f"/api/devices/{dev_id}").status_code == 200
    assert client.get(f"/api/devices/{dev_id}").status_code == 404


def test_secrets_never_returned(client, cfg):
    do_setup(client, cfg)
    token = "123456789:" + "A" * 35
    r = client.put("/api/settings/secrets", json={"telegram_bot_token": token, "smtp_password": "hunter2hunter2"})
    assert r.status_code == 200
    body = client.get("/api/settings").text + client.get("/api/events").text
    assert token not in body and "hunter2" not in body
    assert client.get("/api/settings").json()["secrets"]["telegram_bot_token"] is True
    assert client.put("/api/settings/secrets", json={"telegram_bot_token": "not a token"}).status_code == 422


def test_settings_validation(client, cfg):
    do_setup(client, cfg)
    assert client.put("/api/settings", json={"scan_interval_seconds": 5}).status_code == 422
    assert client.put("/api/settings", json={"interface": "eth0; reboot"}).status_code == 422
    assert client.put("/api/settings", json={"unknown_key": 1}).status_code == 422
    r = client.put("/api/settings", json={"scan_interval_seconds": 600, "cidr": "192.168.1.0/24"})
    assert r.status_code == 200 and set(r.json()["changed"]) == {"scan_interval_seconds", "cidr"}


def test_security_headers(client):
    r = client.get("/api/health")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"


def test_changes_since_last_visit(client, cfg):
    do_setup(client, cfg)
    conn = connect(cfg.db_path)
    apply_scan(conn, [Host("192.168.1.2", "00:11:22:33:44:55", "ACME")])        # baseline
    apply_scan(conn, [Host("192.168.1.2", "00:11:22:33:44:55", "ACME"),
                      Host("192.168.1.3", "00:11:22:33:44:77", None)])
    body = client.get("/api/changes").json()
    assert body["new"]["count"] == 1 and body["total"] == 1
    assert client.post("/api/changes/ack").status_code == 200
    assert client.get("/api/changes").json()["total"] == 0


def test_hostnames_in_inventory(client, cfg):
    do_setup(client, cfg)
    conn = connect(cfg.db_path)
    apply_scan(conn, [Host("192.168.1.2", "00:11:22:33:44:55", "ACME")])
    from fnm.names import store
    dev_id = conn.execute("SELECT id FROM devices").fetchone()[0]
    store.save(conn, dev_id, {"mdns": "kitchen-speaker", "dns": "speaker"}, 1000)
    assert client.get("/api/devices", params={"q": "kitchen"}).json()["total"] == 1
    assert client.get("/api/devices", params={"sort": "hostname"}).status_code == 200
    detail = client.get(f"/api/devices/{dev_id}").json()
    assert detail["hostname"] == "kitchen-speaker"
    assert [h["source"] for h in detail["hostnames"]] == ["mdns", "dns"]
    csv_body = client.get("/api/devices/export", params={"format": "csv"}).text
    assert csv_body.splitlines()[0].startswith("id,name,hostname,hostname_source,")
    assert "kitchen-speaker,mdns" in csv_body
    js = client.get("/api/devices/export", params={"format": "json"}).json()
    assert js["devices"][0]["hostname"] == "kitchen-speaker"
    st = client.get("/api/settings").json()
    assert st["settings"]["names_enabled"] is True and "resolver" in st
    assert client.put("/api/settings", json={"names_sources": ["bogus"]}).status_code == 422
    assert client.post("/api/names/refresh").status_code == 202
    assert conn.execute("SELECT names_checked_at FROM devices").fetchone()[0] is None


def test_backups_status_in_api(cfg, tmp_path):
    from dataclasses import replace
    folder = tmp_path / "daily"
    folder.mkdir()
    (folder / "fnm-backup-20261202-031500.tar.gz").write_bytes(b"x")
    app = create_app(replace(cfg, backup_dir=folder, backup_pull_file=tmp_path / "none.json"),
                     start_background=False)
    with TestClient(app) as c:
        assert c.get("/api/backups").status_code == 401
        do_setup(c, cfg)
        b = c.get("/api/backups").json()
        assert b["scheduled"] is True and b["count"] == 1 and b["copy_state"] == "none"
        assert c.get("/api/settings").json()["backups"]["count"] == 1


def test_events_filter_by_many_types(client, cfg):
    """Actividad asks for a whole group of types at once (devices vs. system)."""
    from fnm.db import add_event
    do_setup(client, cfg)
    conn = connect(cfg.db_path)
    for ty in ("device_new", "device_offline", "ip_changed", "login", "service_started"):
        add_event(conn, ty)
    conn.commit()
    device_types = ["device_new", "device_offline", "device_returned", "ip_changed", "trust_changed", "device_updated",
                    "device_deleted", "device_merged", "device_classified", "hostname_changed", "duplicate_reply"]
    r = client.get("/api/events", params={"type": ",".join(device_types)})
    assert r.status_code == 200
    assert {e["type"] for e in r.json()["items"]} == {"device_new", "device_offline", "ip_changed"}
    assert client.get("/api/events", params={"type": "x" * 401}).status_code == 422
