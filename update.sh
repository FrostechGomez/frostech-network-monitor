#!/usr/bin/env bash
# Frostech Network Monitor — install the code in this folder over the current one.
#   cd frostech-network-monitor && sudo ./update.sh
# Creates a backup first, pulls the new code if this is a git clone and re-runs
# the installer (configuration, inventory and secrets are preserved).
# To update to the latest published release from anywhere: sudo fnm-update
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo ./update.sh" >&2; exit 1; }
cd "$(dirname "${BASH_SOURCE[0]}")"
if command -v fnmctl >/dev/null && [ -f /var/lib/fnm/fnm.db ]; then
  echo "==> Backup before update"
  fnmctl backup --include-secrets
fi
if [ -d .git ]; then
  echo "==> Downloading latest version"
  owner="$(stat -c %U .)"
  runuser -u "$owner" -- git pull --ff-only
fi
exec ./install.sh
