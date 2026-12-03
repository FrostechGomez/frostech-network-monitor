#!/usr/bin/env bash
# Frostech Network Monitor — installer for Raspberry Pi OS / Debian.
#
#   git clone https://github.com/FrostechGomez/frostech-network-monitor.git
#   cd frostech-network-monitor
#   sudo ./install.sh
#
# Safe to run again: it upgrades the code and keeps configuration and data.
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR=/opt/fnm
DATA_DIR=/var/lib/fnm
CONF_DIR=/etc/fnm
BACKUP_DIR=/var/backups/fnm
SIMULATION=false

for arg in "$@"; do
  case "$arg" in
    --simulation) SIMULATION=true ;;
    -h|--help) echo "Usage: sudo ./install.sh [--simulation]"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

c_ok="\033[1;32m"; c_info="\033[1;36m"; c_warn="\033[1;33m"; c_err="\033[1;31m"; c_off="\033[0m"
step() { echo -e "${c_info}==>${c_off} $*"; }
ok()   { echo -e "${c_ok} ✓${c_off} $*"; }
warn() { echo -e "${c_warn} !${c_off} $*"; }
die()  { echo -e "${c_err} ✗ $*${c_off}" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run with sudo:  sudo ./install.sh"
[ -f "$SRC_DIR/pyproject.toml" ] && [ -d "$SRC_DIR/fnm" ] || die "Run this script from the project folder."
[ -f "$SRC_DIR/fnm/web/static/index.html" ] || die "Prebuilt web interface missing (fnm/web/static). Use a release or the main branch."
command -v apt-get >/dev/null || die "This installer supports Debian / Raspberry Pi OS (apt)."
command -v systemctl >/dev/null || die "systemd is required."
if dpkg-query -W -f='${Status}' frostech-network-monitor 2>/dev/null | grep -q ' installed$'; then
  die "FNM is installed from the .deb package here. Update it with: sudo fnm-update"
fi

ARCH="$(uname -m)"
MEM_MB=$(( $(awk '/MemTotal/ {print $2}' /proc/meminfo) / 1024 ))
MODEL="$(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo unknown)"
step "Frostech Network Monitor installer"
echo "    Hardware: $MODEL · $ARCH · ${MEM_MB} MB RAM"
case "$ARCH" in
  aarch64|x86_64) ;;
  armv7l|armv6l) warn "32-bit OS detected. FNM targets Raspberry Pi OS 64-bit; installation may be slow or fail." ;;
esac

step "Installing system packages (python3, venv, arp-scan, iproute2, ssh-keygen)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip arp-scan iproute2 openssh-client >/dev/null
PYV="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || die "Python >= 3.11 required (found $PYV). Use Raspberry Pi OS Bookworm or newer."
ARPSCAN="$(command -v arp-scan || echo /usr/sbin/arp-scan)"
ok "python $PYV · $($ARPSCAN --version 2>&1 | head -n1)"

step "Creating service users"
getent group fnm >/dev/null || groupadd --system fnm
id fnm >/dev/null 2>&1 || useradd --system --gid fnm --home-dir "$DATA_DIR" --no-create-home --shell /usr/sbin/nologin fnm
id fnm-scan >/dev/null 2>&1 || useradd --system --gid fnm --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin fnm-scan
# Group that may read the daily backups (see deploy/fnm-backup-access.sh).
getent group fnm-backup >/dev/null || groupadd --system fnm-backup
ok "fnm (web) and fnm-scan (scanner, CAP_NET_RAW only)"

if systemctl is-active --quiet fnm-web 2>/dev/null; then
  step "Stopping running services for upgrade"
  systemctl stop fnm-web fnm-scanner fnm-names fnm-dhcp 2>/dev/null || true
fi

step "Installing application to $APP_DIR"
install -d -m 0755 "$APP_DIR"
rm -rf "$APP_DIR/src.new"
install -d "$APP_DIR/src.new"
cp -r "$SRC_DIR/fnm" "$SRC_DIR/pyproject.toml" "$SRC_DIR/README.md" "$SRC_DIR/LICENSE" "$APP_DIR/src.new/"
find "$APP_DIR/src.new" -name '__pycache__' -prune -exec rm -rf {} +
rm -rf "$APP_DIR/src"; mv "$APP_DIR/src.new" "$APP_DIR/src"
[ -x "$APP_DIR/venv/bin/python" ] || python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --quiet --upgrade pip
"$APP_DIR/venv/bin/pip" install --quiet "$APP_DIR/src"
chown -R root:root "$APP_DIR"; chmod -R go-w "$APP_DIR"
ok "$("$APP_DIR/venv/bin/fnmctl" --version)"

step "Configuration and data directories"
install -d -m 0750 -o root -g fnm "$CONF_DIR"
if [ ! -f "$CONF_DIR/fnm.toml" ]; then
  sed -e "s|^arp_scan_path = .*|arp_scan_path = \"$ARPSCAN\"|" \
      -e "s|^simulation = .*|simulation = $SIMULATION|" "$SRC_DIR/config.example.toml" > "$CONF_DIR/fnm.toml"
  ok "created $CONF_DIR/fnm.toml"
else
  ok "kept existing $CONF_DIR/fnm.toml"
fi
chown root:fnm "$CONF_DIR/fnm.toml"; chmod 0640 "$CONF_DIR/fnm.toml"
install -d -m 2770 -o fnm -g fnm "$DATA_DIR"
install -m 0755 "$SRC_DIR/deploy/fnmctl-wrapper.sh" /usr/local/bin/fnmctl
install -m 0755 "$SRC_DIR/deploy/fnm-backup-access.sh" /usr/local/sbin/fnm-backup-access
install -m 0755 "$SRC_DIR/deploy/fnm-update.sh" /usr/local/sbin/fnm-update
install -d -m 0755 /usr/local/lib/fnm
install -m 0755 "$SRC_DIR/deploy/fnm-backup-pull.sh" /usr/local/lib/fnm/backup-pull
# What fnm-update uses to check the next release: the code and the release key.
install -m 0644 "$SRC_DIR/deploy/fnm-release.py" /usr/local/lib/fnm/release.py
install -m 0644 "$SRC_DIR/deploy/release-signers" /usr/local/lib/fnm/release-signers
/usr/local/sbin/fnm-backup-access refresh   # keys allowed by an older version
# Daily backups: written by fnm, readable by the fnm-backup group only.
install -d -m 2750 -o fnm -g fnm-backup "$BACKUP_DIR"
runuser -u fnm -- env FNM_CONFIG="$CONF_DIR/fnm.toml" "$APP_DIR/venv/bin/fnmctl" init >/dev/null
chmod 0660 "$DATA_DIR"/fnm.db* 2>/dev/null || true
chgrp fnm "$DATA_DIR"/fnm.db* 2>/dev/null || true
ok "data in $DATA_DIR (owner fnm, group fnm)"

step "Installing systemd services"
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-web.service" /etc/systemd/system/
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-scanner.service" /etc/systemd/system/
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-names.service" /etc/systemd/system/
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-dhcp.service" /etc/systemd/system/
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-backup.service" /etc/systemd/system/
install -m 0644 "$SRC_DIR/deploy/systemd/fnm-backup.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now fnm-scanner fnm-web fnm-names fnm-dhcp >/dev/null 2>&1
systemctl enable --now fnm-backup.timer >/dev/null 2>&1
sleep 3
systemctl is-active --quiet fnm-web || die "fnm-web failed to start: sudo journalctl -u fnm-web -n 50"
systemctl is-active --quiet fnm-scanner || warn "fnm-scanner is not running: sudo journalctl -u fnm-scanner -n 50"
systemctl is-active --quiet fnm-names || warn "fnm-names is not running: sudo journalctl -u fnm-names -n 50"
systemctl is-active --quiet fnm-dhcp || warn "fnm-dhcp is not running: sudo journalctl -u fnm-dhcp -n 50"
ok "fnm-web, fnm-scanner, fnm-names and fnm-dhcp running"
systemctl is-active --quiet fnm-backup.timer && ok "daily backup at 03:15 to $BACKUP_DIR (14 kept)" \
  || warn "the daily backup timer is not active: sudo systemctl status fnm-backup.timer"

PORT="$(awk -F= '/^port/ {gsub(/ /,"",$2); print $2}' "$CONF_DIR/fnm.toml")"
IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')"
HOST="$(hostname).local"
for _ in 1 2 3 4 5; do [ -f "$DATA_DIR/setup-code" ] && break; sleep 1; done

echo
echo -e "${c_ok}Frostech Network Monitor is installed.${c_off}"
echo
echo "  Open:   http://${IP:-<raspberry-ip>}:${PORT:-6767}   (or http://$HOST:${PORT:-6767})"
if [ -f "$DATA_DIR/setup-code" ]; then
  echo -e "  Setup code (one-time): ${c_info}$(cat "$DATA_DIR/setup-code")${c_off}"
  echo "  Show it again with:    sudo fnmctl setup-code"
fi
[ "$SIMULATION" = true ] && echo -e "  ${c_warn}SIMULATION MODE: devices shown are fictitious.${c_off}"
echo
echo "  Do NOT forward this port on your router. FNM is designed for your LAN only."
echo "  Update later with: sudo fnm-update"
echo
