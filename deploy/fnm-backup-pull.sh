#!/bin/sh
# /usr/local/lib/fnm/backup-pull — what an SSH key allowed with fnm-backup-access
# runs, as the user fnm-backup, whatever command the other side asked for.
#
# rrsync -ro lets that command only read /var/backups/fnm with rsync. When the
# copy ends well, the time and the address of the copier are written to
# /var/lib/fnm-backup-state/last-pull.json, so FNM's web page can say when the
# backups were last copied and warn when that stops.
RRSYNC="$(command -v rrsync || echo /usr/bin/rrsync)"
STATE=/var/lib/fnm-backup-state

"$RRSYNC" -ro /var/backups/fnm/
rc=$?
if [ "$rc" -eq 0 ] && [ -d "$STATE" ] && [ -w "$STATE" ]; then
  from="${SSH_CLIENT%% *}"
  case "$from" in *[!0-9a-fA-F.:]*) from="" ;; esac   # an address, or nothing
  printf '{"at": %s, "from": "%s"}\n' "$(date +%s)" "$from" > "$STATE/.last-pull.json" \
    && mv -f "$STATE/.last-pull.json" "$STATE/last-pull.json"
fi
exit "$rc"
