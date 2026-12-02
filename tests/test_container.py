"""The container supervisor: starts every service, restarts crashes with backoff, stops cleanly."""

import sys

from fnm import container


def cmd(script):
    return lambda name: [sys.executable, "-c", script[name]]


def test_starts_all_and_restarts_a_crash_with_backoff():
    sup = container.Supervisor(("ok", "crash"), cmd({"ok": "import time; time.sleep(30)", "crash": "raise SystemExit(3)"}))
    sup.check(0.0)
    assert all(c.proc for c in sup.children)
    sup.children[1].proc.wait()
    sup.check(1.0)
    crash = sup.children[1]
    assert crash.proc is None and crash.restart_at == 2.0 and crash.backoff == 2.0 and crash.restarts == 1
    sup.check(1.5)
    assert crash.proc is None                      # still waiting
    sup.check(2.0)
    assert crash.proc is not None                  # restarted
    sup.stop()
    assert all(c.proc.poll() is not None for c in sup.children)


def test_dhcp_finishing_cleanly_is_not_restarted():
    sup = container.Supervisor(("fnm-dhcp",), cmd({"fnm-dhcp": "pass"}))
    sup.check(0.0)
    sup.children[0].proc.wait()
    sup.check(1.0)
    sup.check(100.0)
    assert sup.children[0].proc is None and sup.children[0].restarts == 0


def test_stop_kills_what_ignores_sigterm(monkeypatch):
    monkeypatch.setattr(container, "STOP_TIMEOUT", 0.5)
    script = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(30)"
    sup = container.Supervisor(("stubborn",), cmd({"stubborn": script}))
    sup.check(0.0)
    import time
    time.sleep(0.3)
    sup.stop()
    assert sup.children[0].proc.poll() is not None


def test_commands_use_the_installed_scripts_or_modules():
    assert container._command("fnm-web")[-1] in ("fnm.web.app",) or container._command("fnm-web")[0].endswith("fnm-web")
