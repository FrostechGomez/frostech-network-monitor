#!/bin/sh
# /usr/local/bin/fnmctl — runs the admin tool as the "fnm" service user so
# files it creates keep the right owner and permissions.
set -e
FNMCTL=/opt/fnm/venv/bin/fnmctl
export FNM_CONFIG=/etc/fnm/fnm.toml
if [ "$(id -u)" -ne 0 ]; then
  echo "fnmctl must be run with sudo: sudo fnmctl $*" >&2
  exit 1
fi
if [ "$1" = "restore" ] && [ -n "$2" ] && [ -f "$2" ]; then
  tmp=/var/lib/fnm/.restore-$$.tar.gz
  install -o fnm -g fnm -m 0600 "$2" "$tmp"
  shift 2
  trap 'rm -f "$tmp"' EXIT
  systemctl stop fnm-scanner fnm-web fnm-names fnm-dhcp 2>/dev/null || true
  rc=0
  runuser -u fnm -- env FNM_CONFIG="$FNM_CONFIG" FNM_SERVICES_STOPPED=1 "$FNMCTL" restore "$tmp" "$@" || rc=$?
  systemctl start fnm-scanner fnm-web fnm-names fnm-dhcp
  [ "$rc" -eq 0 ] && echo "FNM services started again."
  exit "$rc"
fi
exec runuser -u fnm -- env FNM_CONFIG="$FNM_CONFIG" "$FNMCTL" "$@"
