#!/usr/bin/env bash
# Frostech Network Monitor — uninstaller.
#   sudo ./uninstall.sh            remove the application, KEEP data and config
#   sudo ./uninstall.sh --purge    also delete inventory, settings, secrets and backups
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo ./uninstall.sh" >&2; exit 1; }
if dpkg-query -W -f='${Status}' frostech-network-monitor 2>/dev/null | grep -q ' installed$'; then
  echo "FNM is installed from the .deb package. Remove it with: sudo apt remove frostech-network-monitor" >&2
  echo "(or 'sudo apt purge frostech-network-monitor' to also delete its data)" >&2
  exit 1
fi
PURGE=false
[ "${1:-}" = "--purge" ] && PURGE=true

systemctl disable --now fnm-web fnm-scanner fnm-names fnm-dhcp fnm-backup.timer 2>/dev/null || true
rm -f /etc/systemd/system/fnm-web.service /etc/systemd/system/fnm-scanner.service /etc/systemd/system/fnm-names.service /etc/systemd/system/fnm-dhcp.service
rm -f /etc/systemd/system/fnm-backup.service /etc/systemd/system/fnm-backup.timer
systemctl daemon-reload
rm -rf /opt/fnm
rm -f /usr/local/bin/fnmctl /usr/local/sbin/fnm-backup-access /usr/local/sbin/fnm-update
rm -rf /usr/local/lib/fnm
# Nothing may copy the backups any more once FNM is gone.
[ -f /var/lib/fnm-backup/.ssh/authorized_keys ] && : > /var/lib/fnm-backup/.ssh/authorized_keys
echo "Application removed."

if $PURGE; then
  read -r -p "Delete ALL data in /var/lib/fnm, /etc/fnm and /var/backups/fnm (inventory, secrets, backups)? Type 'delete': " ans
  if [ "$ans" = "delete" ]; then
    rm -rf /var/lib/fnm /etc/fnm /var/backups/fnm /var/lib/fnm-backup-state
    userdel -r fnm-backup 2>/dev/null || true
    groupdel fnm-backup 2>/dev/null || true
    userdel fnm-scan 2>/dev/null || true
    userdel fnm 2>/dev/null || true
    groupdel fnm 2>/dev/null || true
    echo "Data, configuration and service users deleted."
  else
    echo "Purge cancelled; data kept."
  fi
else
  echo "Data kept in /var/lib/fnm, /etc/fnm and /var/backups/fnm (reinstall to reuse it, or run with --purge)."
fi
echo "arp-scan and python3 packages were left installed (other software may use them)."
