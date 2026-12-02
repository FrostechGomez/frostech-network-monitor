"""FNM behind a reverse proxy (HTTPS): the client's address and the cookie."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from fnm import security
from fnm.config import load_config
from fnm.web.api import client_ip
from fnm.web.app import create_app


def _request(peer, xff=None, proxies=()):
    cfg = SimpleNamespace(trusted_proxies=tuple(proxies))
    return SimpleNamespace(
        client=SimpleNamespace(host=peer) if peer else None,
        headers={"x-forwarded-for": xff} if xff is not None else {},
        app=SimpleNamespace(state=SimpleNamespace(ctx=SimpleNamespace(cfg=cfg))))


@pytest.mark.parametrize("peer,xff,proxies,expected", [
    # No proxy configured: the header is ignored, whoever connects is the client.
    ("192.168.1.20", "1.2.3.4", (), "192.168.1.20"),
    # Caddy on the same Pi.
    ("127.0.0.1", "192.168.1.20", ("127.0.0.1",), "192.168.1.20"),
    # The client wrote its own X-Forwarded-For and the proxy appended the real address:
    # the left part is the client's word, so it must not count.
    ("127.0.0.1", "10.9.9.9, 192.168.1.20", ("127.0.0.1",), "192.168.1.20"),
    # Two trusted proxies in a row, as a network.
    ("172.18.0.2", "192.168.1.20, 172.18.0.5", ("172.18.0.0/16",), "192.168.1.20"),
    # Connections from anything that is not a trusted proxy keep their own address.
    ("192.168.1.66", "127.0.0.1", ("127.0.0.1",), "192.168.1.66"),
    # Trusted proxy without the header, or with garbage in it.
    ("127.0.0.1", None, ("127.0.0.1",), "127.0.0.1"),
    ("127.0.0.1", "not-an-ip", ("127.0.0.1",), "127.0.0.1"),
    ("127.0.0.1", "not-an-ip, 192.168.1.20", ("127.0.0.1",), "192.168.1.20"),
    # IPv6 and a bad entry in the configuration.
    ("::1", "fd00::20", ("bogus", "::1"), "fd00::20"),
])
def test_client_address(peer, xff, proxies, expected):
    assert client_ip(_request(peer, xff, proxies)) == expected


def test_trusted_proxies_from_the_environment(tmp_path, monkeypatch):
    conf = tmp_path / "fnm.toml"
    conf.write_text('[server]\ntrusted_proxies = ["10.0.0.1"]\n')
    assert load_config(conf).trusted_proxies == ("10.0.0.1",)
    monkeypatch.setenv("FNM_TRUSTED_PROXIES", "127.0.0.1, 172.17.0.0/16")
    assert load_config(conf).trusted_proxies == ("127.0.0.1", "172.17.0.0/16")


def test_secure_cookie_over_https(cfg, monkeypatch):
    monkeypatch.setattr(security, "SCRYPT_N", 2 ** 12)
    app = create_app(replace(cfg, cookie_secure=True), start_background=False)
    with TestClient(app, base_url="https://fnm.test") as c:
        code = cfg.setup_code_path.read_text().strip()
        r = c.post("/api/setup", json={"setup_code": code, "username": "frost",
                                       "password": "a-very-good-passphrase"})
        assert r.status_code == 200
        assert "; secure" in r.headers["set-cookie"].lower()
        assert c.get("/api/overview").status_code == 200
