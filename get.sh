#!/usr/bin/env bash
# Frostech Network Monitor: install (or update) FNM with one command on a
# Raspberry Pi or any 64-bit Debian / Raspberry Pi OS / Ubuntu that is already
# running. Nothing else on the machine is changed or removed.
#
#   curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
#
# It downloads the .deb package of the latest release from GitHub, checks it is
# signed with FNM's release key (below), installs it with apt and shows the
# address to open and the one-time setup code. If FNM is already installed
# from the package, it updates it instead (sudo fnm-update).
set -euo pipefail

REPO="${FNM_REPO:-FrostechGomez/frostech-network-monitor}"
PACKAGE=frostech-network-monitor
# FNM's release signing key; the same as deploy/release-signers.
SIGNERS='fnm-release namespaces="fnm-release" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIA8dYsrt8vntfT3qjGG/XmCbo8rJgDTsqn1TRMPssG0F fnm-release'

# Everything runs from main(), at the very end: a download cut in half runs nothing.
main() {
  export LC_ALL=C.UTF-8 LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive
  if [ -t 1 ]; then B="\033[1m"; G="\033[1;32m"; C="\033[1;36m"; R="\033[1;31m"; O="\033[0m"; else B=""; G=""; C=""; R=""; O=""; fi
  step() { printf "${C}==>${O} %s\n" "$*"; }
  die()  { printf "${R}FNM could not be installed:${O} %s\n" "$*" >&2; exit 1; }

  [ "$(id -u)" -eq 0 ] || die "run it with sudo:  curl -fsSL https://raw.githubusercontent.com/$REPO/main/get.sh | sudo bash"
  command -v apt-get >/dev/null && command -v dpkg >/dev/null || die "this needs Raspberry Pi OS, Debian or Ubuntu (apt)."
  [ -d /run/systemd/system ] || die "this needs systemd running (a normal Raspberry Pi OS, Debian or Ubuntu)."
  ARCH="$(dpkg --print-architecture)"
  case "$ARCH" in
    arm64|amd64) ;;
    armhf|armel) die "this is a 32-bit system. FNM needs Raspberry Pi OS 64-bit (or another 64-bit system)." ;;
    *) die "unsupported architecture $ARCH (FNM has packages for arm64 and amd64)." ;;
  esac
  if command -v python3 >/dev/null && ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    die "this system has Python $(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])'); FNM needs 3.11 or newer (Raspberry Pi OS Bookworm or newer, Debian 12+, Ubuntu 24.04+)."
  fi

  if dpkg-query -W -f='${Status}' "$PACKAGE" 2>/dev/null | grep -q ' installed$' && [ -x /usr/local/sbin/fnm-update ]; then
    step "FNM is already installed; updating it"
    exec /usr/local/sbin/fnm-update --yes </dev/null
  fi

  WORK="$(mktemp -d /tmp/fnm-get.XXXXXX)"
  trap 'rm -rf "$WORK"' EXIT
  chmod 0755 "$WORK"   # apt reads the package as its own user
  LOG="$WORK/install.log"

  step "Preparing the system"
  apt-get update -qq </dev/null >>"$LOG" 2>&1 || die "apt-get update failed (is the machine on the internet?). Details: $(tail -n 3 "$LOG")"
  for tool in curl ssh-keygen; do
    command -v "$tool" >/dev/null || apt-get install -y -qq curl openssh-client </dev/null >>"$LOG" 2>&1 || die "could not install curl and openssh-client"
  done
  fetch() { curl --proto '=https' --tlsv1.2 -fsSL --retry 3 --connect-timeout 20 -H 'User-Agent: fnm-get' ${2:+-o "$2"} "$1"; }

  step "Finding the latest version"
  TAG="$(fetch "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null | grep -o '"tag_name": *"[^"]*"' | head -n1 | sed 's/.*"\([^"]*\)"$/\1/' || true)"
  [[ "$TAG" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]] || die "could not ask GitHub for the latest version (is the machine on the internet?)"
  VERSION="${BASH_REMATCH[1]}"
  DEB="${PACKAGE}_${VERSION}_${ARCH}.deb"

  step "Downloading FNM $VERSION"
  fetch "https://github.com/$REPO/releases/download/$TAG/$DEB" "$WORK/$DEB" || die "could not download $DEB"
  fetch "https://github.com/$REPO/releases/download/$TAG/$DEB.sig" "$WORK/$DEB.sig" || die "FNM $VERSION has no signature; not installing it"

  step "Checking the signature"
  printf '%s\n' "$SIGNERS" > "$WORK/signers"
  ssh-keygen -Y verify -f "$WORK/signers" -I fnm-release -n fnm-release -s "$WORK/$DEB.sig" < "$WORK/$DEB" >>"$LOG" 2>&1 \
    || die "the downloaded package is NOT signed by FNM's release key. Nothing was installed."
  [ "$(dpkg-deb -f "$WORK/$DEB" Package)" = "$PACKAGE" ] && [ "$(dpkg-deb -f "$WORK/$DEB" Version)" = "$VERSION" ] \
    && [ "$(dpkg-deb -f "$WORK/$DEB" Architecture)" = "$ARCH" ] || die "the downloaded file is not FNM $VERSION for $ARCH"
  chmod 0644 "$WORK/$DEB"

  step "Installing (this takes a minute or two)"
  apt-get install -y -q "$WORK/$DEB" </dev/null >>"$LOG" 2>&1 || { tail -n 15 "$LOG" >&2; die "apt could not install the package (details above)"; }

  CONF=/etc/fnm/fnm.toml
  port="$(awk -F= '/^[[:space:]]*\[/ {s = ($0 ~ /^[[:space:]]*\[server\]/)}
    s && $1 ~ /^[[:space:]]*port[[:space:]]*$/ {sub(/#.*/, "", $2); gsub(/[ "\t]/, "", $2); print $2; exit}' "$CONF" 2>/dev/null)"
  port="${port:-6767}"
  ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}')"
  # Wait for the web to answer; if no account exists yet, it writes the setup code.
  health=""
  for _ in $(seq 1 30); do
    health="$(curl -fs --max-time 2 "http://127.0.0.1:$port/api/health" 2>/dev/null || true)"
    [ -n "$health" ] && break; sleep 1
  done
  if printf '%s' "$health" | grep -q '"setup_required":true'; then
    for _ in $(seq 1 10); do [ -s /var/lib/fnm/setup-code ] && break; sleep 1; done
  fi
  code="$(tr -dc 'A-Za-z0-9' < /var/lib/fnm/setup-code 2>/dev/null || true)"
  [ -n "$health" ] || printf "${R}  ! The web did not answer yet: sudo systemctl status fnm-web${O}\n"

  echo
  printf "${G}  ✓ Frostech Network Monitor $VERSION is installed and watching your network.${O}\n"
  echo
  printf "  1. Open in your browser:   ${B}http://${ip:-<this-machine-ip>}:${port}${O}\n"
  printf "     (or http://%s.local:%s)\n" "$(hostname)" "$port"
  if [ -n "$code" ]; then
    printf "  2. Setup code:             ${B}%s${O}\n" "$code"
    echo "     Enter it to create your account. Show it again: sudo fnmctl setup-code"
  else
    echo "  2. Sign in with your existing account."
  fi
  echo
  echo "  Update later:  sudo fnm-update        Remove:  sudo apt remove $PACKAGE"
  echo "  Do NOT open this port on your router: FNM is for your home network only."
  echo
}

main "$@"
