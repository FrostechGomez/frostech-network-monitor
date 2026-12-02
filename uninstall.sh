#!/usr/bin/env bash
# Frostech Network Monitor — uninstaller.
#   sudo ./uninstall.sh            remove the application, KEEP data and config
#   sudo ./uninstall.sh --purge    also delete inventory, settings, secrets and backups
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo ./uninstall.sh" >&2; exit 1; }
PURGE=false
[ "${1:-}" = "--purge" ] && PURGE=true

systemctl disable --now fnm-web fnm-scanner fnm-names fnm-dhcp 2>/dev/null || true
rm -f /etc/systemd/system/fnm-web.service /etc/systemd/system/fnm-scanner.service /etc/systemd/system/fnm-names.service /etc/systemd/system/fnm-dhcp.service
systemctl daemon-reload
rm -rf /opt/fnm
rm -f /usr/local/bin/fnmctl
echo "Application removed."

if $PURGE; then
  read -r -p "Delete ALL data in /var/lib/fnm and /etc/fnm (inventory, secrets, backups)? Type 'delete': " ans
  if [ "$ans" = "delete" ]; then
    rm -rf /var/lib/fnm /etc/fnm
    userdel fnm-scan 2>/dev/null || true
    userdel fnm 2>/dev/null || true
    groupdel fnm 2>/dev/null || true
    echo "Data, configuration and service users deleted."
  else
    echo "Purge cancelled; data kept."
  fi
else
  echo "Data kept in /var/lib/fnm and /etc/fnm (reinstall to reuse it, or run with --purge)."
fi
echo "arp-scan and python3 packages were left installed (other software may use them)."
