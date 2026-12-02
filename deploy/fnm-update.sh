#!/usr/bin/env bash
# /usr/local/sbin/fnm-update — update FNM to the latest published release.
#
#   sudo fnm-update                   install the latest release if it is newer
#   sudo fnm-update --check           only say whether there is a newer one
#   sudo fnm-update --version v0.5.0  install that release (also to go back)
#   sudo fnm-update --yes             do not ask before installing
#   sudo fnm-update --allow-unsigned  also install a release with no signature
#
# It asks GitHub (over HTTPS) which release is the latest, downloads that tag's
# source archive, checks it is an FNM release of that version and that every
# file matches the manifest signed with FNM's release key, and runs its
# update.sh, which makes a backup first and keeps configuration and data.
# If FNM was installed from the .deb package, it downloads that release's
# package instead, checks its signature, makes a backup and installs it with apt.
# Only this command connects to GitHub; the FNM services never do.
#
# The release key and the code that checks it are the ones already installed
# (/usr/local/lib/fnm), never the ones in the download.
set -euo pipefail

REPO="${FNM_REPO:-FrostechGomez/frostech-network-monitor}"
API="https://api.github.com/repos/$REPO"
FNMCTL=/opt/fnm/venv/bin/fnmctl
LIB=/usr/local/lib/fnm
SIGNERS="$LIB/release-signers"
PACKAGE=frostech-network-monitor

die() { echo "fnm-update: $*" >&2; exit 1; }
usage() { sed -n '3,8p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

CHECK=false; YES=false; WANT=""; UNSIGNED=false
while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK=true ;;
    --yes|-y) YES=true ;;
    --allow-unsigned) UNSIGNED=true ;;
    --version) [ $# -ge 2 ] || die "--version needs a tag, e.g. v0.5.0"; WANT="$2"; shift ;;
    -h|--help) usage 0 ;;
    *) echo "fnm-update: unknown option $1" >&2; usage 1 ;;
  esac
  shift
done

$CHECK || [ "$(id -u)" -eq 0 ] || die "run it with sudo: sudo fnm-update"
command -v curl >/dev/null || die "curl is needed: sudo apt install curl"
command -v python3 >/dev/null || die "python3 is needed"
$CHECK || [ -f "$LIB/release.py" ] || die "$LIB/release.py is missing; reinstall FNM with ./update.sh"

fetch() {  # fetch URL [OUTFILE]: HTTPS only, follows GitHub's redirect to its download host
  curl --proto '=https' --tlsv1.2 -fsSL --retry 2 --connect-timeout 15 --max-time 300 \
       -H 'User-Agent: fnm-update' ${2:+-o "$2"} "$1"
}
release() { python3 -I "$LIB/release.py" "$@"; }

from_package() { dpkg-query -W -f='${Status}' "$PACKAGE" 2>/dev/null | grep -q ' installed$'; }
version_of_tag() { [[ "$1" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]] && echo "${BASH_REMATCH[1]}"; }
newer() { python3 -c 'import sys; a,b=(tuple(map(int,v.split("."))) for v in sys.argv[1:]); sys.exit(0 if a>b else 1)' "$1" "$2"; }

INSTALLED=""
[ -x "$FNMCTL" ] && INSTALLED="$("$FNMCTL" --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)"

if [ -n "$WANT" ]; then
  TAG="$WANT"
  version_of_tag "$TAG" >/dev/null || die "'$TAG' is not a release tag (expected vX.Y.Z)"
  fetch "$API/releases/tags/$TAG" >/dev/null 2>&1 || die "there is no published release $TAG"
else
  JSON="$(fetch "$API/releases/latest")" || die "could not reach GitHub (is the Pi on the internet?)"
  TAG="$(printf '%s' "$JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tag_name",""))')"
  version_of_tag "$TAG" >/dev/null || die "GitHub's latest release has an unexpected tag: '$TAG'"
fi
VERSION="$(version_of_tag "$TAG")"
NOTES="https://github.com/$REPO/releases/tag/$TAG"

echo "Installed: ${INSTALLED:-none}"
echo "Release:   $VERSION  ($NOTES)"
if [ -z "$WANT" ] && [ -n "$INSTALLED" ] && ! newer "$VERSION" "$INSTALLED"; then
  echo "FNM is up to date."
  exit 0
fi
if $CHECK; then
  echo "A newer version is available: sudo fnm-update"
  exit 0
fi

if ! $YES; then
  [ -t 0 ] || die "not asking without a terminal; add --yes"
  read -r -p "Install FNM $VERSION? A backup is made first. [y/N] " ans
  case "$ans" in y|Y|s|S|yes|si|sí) ;; *) echo "Cancelled."; exit 0 ;; esac
fi

WORK="$(mktemp -d /tmp/fnm-update.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT
ASSETS="https://github.com/$REPO/releases/download/$TAG"

if from_package; then
  ARCH="$(dpkg --print-architecture)"
  DEB="${PACKAGE}_${VERSION}_${ARCH}.deb"
  echo "==> Downloading $DEB"
  fetch "$ASSETS/$DEB" "$WORK/$DEB" || die "release $TAG has no package for $ARCH"
  if fetch "$ASSETS/$DEB.sig" "$WORK/$DEB.sig" 2>/dev/null; then
    release verify-deb "$WORK/$DEB" "$VERSION" "$ARCH" "$WORK/$DEB.sig" "$SIGNERS" \
      || die "the FNM $VERSION package is NOT signed by FNM's release key. Nothing was installed."
    echo "==> Signature checked: the package is the one FNM's release key signed"
  elif $UNSIGNED; then
    echo "WARNING: the FNM $VERSION package has no signature; installing it because of --allow-unsigned." >&2
  else
    die "the FNM $VERSION package has no signature. To install it anyway: --allow-unsigned"
  fi
  if [ -f /var/lib/fnm/fnm.db ]; then
    echo "==> Backup before update"
    /usr/local/bin/fnmctl backup --include-secrets
  fi
  echo "==> Installing FNM $VERSION"
  chmod 0755 "$WORK"; chmod 0644 "$WORK/$DEB"   # apt reads it as its own user
  DEBIAN_FRONTEND=noninteractive apt-get install -y --allow-downgrades "$WORK/$DEB"
  echo
  echo "FNM $VERSION installed. What changed: $NOTES"
  exit 0
fi

echo "==> Downloading $TAG"
fetch "https://github.com/$REPO/archive/refs/tags/$TAG.tar.gz" "$WORK/src.tar.gz" || die "download failed"

# The archive must hold one folder with FNM's installer and the expected version,
# and nothing that would extract outside it.
release check "$WORK/src.tar.gz" "$WORK" "$VERSION" || die "the downloaded archive is not a valid FNM $VERSION release"
ROOT="$(cat "$WORK/root")"

# Every file must match the manifest signed with FNM's release key.
if fetch "$ASSETS/fnm-$VERSION.manifest" "$WORK/manifest" 2>/dev/null \
   && fetch "$ASSETS/fnm-$VERSION.manifest.sig" "$WORK/manifest.sig" 2>/dev/null; then
  release verify "$ROOT" "$VERSION" "$WORK/manifest" "$WORK/manifest.sig" "$SIGNERS" \
    || die "FNM $VERSION is NOT signed by FNM's release key. Nothing was installed."
  echo "==> Signature checked: every file is the one FNM's release key signed"
elif $UNSIGNED; then
  echo "WARNING: FNM $VERSION has no signature; installing it because of --allow-unsigned." >&2
else
  die "FNM $VERSION has no signature (releases before 0.7.0 were not signed). To install it anyway: --allow-unsigned"
fi
chmod 0755 "$ROOT"/install.sh "$ROOT"/update.sh

echo "==> Installing FNM $VERSION"
"$ROOT/update.sh"
echo
echo "FNM $VERSION installed. What changed: $NOTES"
