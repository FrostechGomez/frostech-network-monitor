import pytest

from fnm import arpscan
from fnm.netutil import is_random_mac, is_valid_cidr, is_valid_iface, normalize_mac

SAMPLE = (
    "192.168.1.1\taa:bb:cc:00:00:01\tTP-LINK TECHNOLOGIES CO.,LTD.\n"
    "192.168.1.20\tDA:A1:19:00:00:02\t(Unknown: locally administered)\n"
    "192.168.1.30\taa:bb:cc:00:00:03\tRaspberry Pi Trading Ltd\n"
    "192.168.1.30\taa:bb:cc:00:00:03\tRaspberry Pi Trading Ltd (DUP: 2)\n"
    "192.168.1.40\taa:bb:cc:00:00:04\t(Unknown)\n"
    "garbage line\n"
    "999.1.1.1\taa:bb:cc:00:00:05\tX\n"
)


def test_parse_output():
    r = arpscan.parse_output(SAMPLE)
    macs = {h.mac: h for h in r.hosts}
    assert len(r.hosts) == 4
    assert macs["da:a1:19:00:00:02"].vendor is None
    assert macs["aa:bb:cc:00:00:04"].vendor is None
    assert macs["aa:bb:cc:00:00:01"].vendor.startswith("TP-LINK")
    assert len(r.duplicates) == 1


def test_parse_ip_conflict_is_reported():
    r = arpscan.parse_output("10.0.0.5\taa:aa:aa:aa:aa:01\tA\n10.0.0.5\taa:aa:aa:aa:aa:02\tB\n")
    assert len(r.hosts) == 2
    assert r.duplicates[0].mac == "aa:aa:aa:aa:aa:02"


@pytest.mark.parametrize("iface", ["eth0; rm -rf /", "-v", "../x", "", "a" * 20, "eth0 --foo"])
def test_invalid_iface_rejected(iface):
    assert not is_valid_iface(iface)
    with pytest.raises(arpscan.ScanError):
        arpscan.build_command("/usr/sbin/arp-scan", iface, "192.168.1.0/24", 2, 500)


@pytest.mark.parametrize("cidr", ["10.0.0.0/8", "192.168.1.1", "127.0.0.0/24", "--localnet", "x/24"])
def test_invalid_cidr_rejected(cidr):
    assert not is_valid_cidr(cidr)


def test_build_command_is_list_without_shell():
    cmd = arpscan.build_command("/usr/sbin/arp-scan", "eth0", "192.168.1.0/24", 2, 500)
    assert cmd[0] == "/usr/sbin/arp-scan"
    assert cmd[-2:] == ["--", "192.168.1.0/24"]


def test_run_missing_binary():
    with pytest.raises(arpscan.ScanError):
        arpscan.run("/nonexistent/arp-scan", "eth0", "192.168.1.0/24", retry=1, timeout_ms=100,
                    overall_timeout=5)


def test_mac_helpers():
    assert normalize_mac("AA-BB-CC-DD-EE-FF") == "aa:bb:cc:dd:ee:ff"
    assert normalize_mac("nope") is None
    assert is_random_mac("da:00:00:00:00:00")
    assert not is_random_mac("00:1a:2b:00:00:00")
