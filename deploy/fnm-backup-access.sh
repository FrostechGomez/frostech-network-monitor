#!/bin/sh
# /usr/local/sbin/fnm-backup-access — let another machine (a NAS) copy FNM's
# daily backups, read-only, with an SSH key.
#
#   sudo fnm-backup-access add "ssh-ed25519 AAAA... nas"   allow this key
#   sudo fnm-backup-access remove                          remove every key
#   sudo fnm-backup-access status                          show keys and backups
#
# The key belongs to the user "fnm-backup", which can do exactly one thing:
# read /var/backups/fnm through rsync (rrsync -ro). No shell, no forwarding,
# no other folder. The NAS then runs, for example:
#   rsync -a fnm-backup@<pi>:./ /path/on/the/nas/
set -eu

USER_NAME=fnm-backup
DIR=/var/backups/fnm
HOME_DIR=/var/lib/fnm-backup
KEYS="$HOME_DIR/.ssh/authorized_keys"
RRSYNC="$(command -v rrsync || echo /usr/bin/rrsync)"
PULL=/usr/local/lib/fnm/backup-pull       # runs rrsync -ro and records each copy
STATE=/var/lib/fnm-backup-state

die() { echo "fnm-backup-access: $*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || die "run it with sudo"

ensure_user() {
  getent group "$USER_NAME" >/dev/null || groupadd --system "$USER_NAME"
  # A real shell is needed for sshd to run the forced command; the key's
  # options are what restrict it.
  id "$USER_NAME" >/dev/null 2>&1 || useradd --system --gid "$USER_NAME" \
    --home-dir "$HOME_DIR" --create-home --shell /bin/sh "$USER_NAME"
  passwd -l "$USER_NAME" >/dev/null 2>&1 || true
  install -d -m 0750 -o root -g "$USER_NAME" "$HOME_DIR"
  install -d -m 0750 -o root -g "$USER_NAME" "$HOME_DIR/.ssh"
  # The only place fnm-backup can write: when the last copy happened (fnm-web reads it).
  install -d -m 0755 -o "$USER_NAME" -g "$USER_NAME" "$STATE"
}

key_line() { printf 'restrict,command="%s" %s\n' "$PULL" "$1"; }

case "${1:-status}" in
  add)
    key="${2:-}"
    [ -n "$key" ] || die 'give the public key: sudo fnm-backup-access add "ssh-ed25519 AAAA... nas"'
    printf '%s' "$key" | grep -Eq '^(ssh-ed25519|ecdsa-sha2-nistp(256|384|521)|ssh-rsa) [A-Za-z0-9+/=]+( [^"]*)?$' \
      || die "that does not look like one SSH public key line"
    [ -x "$RRSYNC" ] || die "rrsync not found (it comes with the rsync package: sudo apt install rsync)"
    "$RRSYNC" -h >/dev/null 2>&1 || die "$RRSYNC does not run (it needs python3)"
    [ -d "$DIR" ] || die "$DIR does not exist; install or update FNM first"
    [ -x "$PULL" ] || die "$PULL is missing; install or update FNM first"
    ensure_user
    touch "$KEYS"
    grep -qF -- "$key" "$KEYS" 2>/dev/null || key_line "$key" >> "$KEYS"
    chown root:"$USER_NAME" "$KEYS"; chmod 0640 "$KEYS"
    echo "Key allowed. It can only read $DIR (rsync, read-only)."
    ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')"
    echo "From the NAS:  rsync -a $USER_NAME@${ip:-<pi-ip>}:./ /path/on/the/nas/"
    ;;
  refresh)
    # After an update: give the keys already allowed the current forced command.
    [ -s "$KEYS" ] || exit 0
    ensure_user
    tmp="$(mktemp)"
    sed -n 's/^restrict,command="[^"]*" //p' "$KEYS" | while IFS= read -r k; do key_line "$k"; done > "$tmp"
    cat "$tmp" > "$KEYS"; rm -f "$tmp"
    chown root:"$USER_NAME" "$KEYS"; chmod 0640 "$KEYS"
    ;;
  remove)
    [ -f "$KEYS" ] && : > "$KEYS"
    echo "All keys removed; nothing can copy the backups now."
    ;;
  status)
    if [ -s "$KEYS" ]; then
      echo "Allowed keys:"; sed 's/.*" //' "$KEYS" | sed 's/^/  /'
    else
      echo "No keys allowed (add one with: sudo fnm-backup-access add \"ssh-ed25519 ...\")"
    fi
    echo "Backups in $DIR:"
    ls -1t "$DIR"/fnm-backup-*.tar.gz 2>/dev/null | head -n 5 | sed 's/^/  /' || true
    systemctl list-timers fnm-backup.timer --no-pager 2>/dev/null | sed -n '2p' | sed 's/^/  next: /' || true
    ;;
  *) die "usage: fnm-backup-access add KEY | remove | status | refresh" ;;
esac
