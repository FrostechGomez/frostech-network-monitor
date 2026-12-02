from fnm import security
from fnm.secrets_store import SecretStore


def test_hash_and_verify():
    h = security.hash_password("correct horse battery", n=2 ** 12)
    assert h.startswith("scrypt$")
    assert security.verify_password("correct horse battery", h)
    assert not security.verify_password("wrong", h)
    assert not security.verify_password("x", "garbage")


def test_password_policy():
    assert "too_short" in security.password_problems("short")
    assert "contains_username" in security.password_problems("adminadmin123", "admin")
    assert security.password_problems("a-long-unique-passphrase", "admin") == []


def test_secret_store_permissions(tmp_path):
    s = SecretStore(tmp_path / "secrets.json")
    s.set("telegram_bot_token", "123:abc")
    assert s.get("telegram_bot_token") == "123:abc"
    assert (tmp_path / "secrets.json").stat().st_mode & 0o777 == 0o600
    assert s.status() == {"telegram_bot_token": True, "smtp_password": False, "mqtt_password": False,
                        "router_password": False}
    s.set("telegram_bot_token", None)
    assert s.status()["telegram_bot_token"] is False
