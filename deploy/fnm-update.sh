#!/usr/bin/env bash
# /usr/local/sbin/fnm-update — update FNM to the latest published release.
#
#   sudo fnm-update                   install the latest release if it is newer
#   sudo fnm-update --check           only say whether there is a newer one
#   sudo fnm-update --version v0.5.0  install that release (also to go back)
#   sudo fnm-update --yes             do not ask before installing
#
# It asks GitHub (over HTTPS) which release is the latest, downloads that tag's
# source archive, checks it is an FNM release of that version and runs its
# update.sh, which makes a backup first and keeps configuration and data.
# Only this command connects to GitHub; the FNM services never do.
set -euo pipefail

REPO="${FNM_REPO:-FrostechGomez/frostech-network-monitor}"
API="https://api.github.com/repos/$REPO"
FNMCTL=/opt/fnm/venv/bin/fnmctl

die() { echo "fnm-update: $*" >&2; exit 1; }
usage() { sed -n '3,7p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

CHECK=false; YES=false; WANT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK=true ;;
    --yes|-y) YES=true ;;
    --version) [ $# -ge 2 ] || die "--version needs a tag, e.g. v0.5.0"; WANT="$2"; shift ;;
    -h|--help) usage 0 ;;
    *) echo "fnm-update: unknown option $1" >&2; usage 1 ;;
  esac
  shift
done

$CHECK || [ "$(id -u)" -eq 0 ] || die "run it with sudo: sudo fnm-update"
command -v curl >/dev/null || die "curl is needed: sudo apt install curl"
command -v python3 >/dev/null || die "python3 is needed"

fetch() {  # fetch URL [OUTFILE]: HTTPS only, follows GitHub's redirect to its download host
  curl --proto '=https' --tlsv1.2 -fsSL --retry 2 --connect-timeout 15 --max-time 300 \
       -H 'Accept: application/vnd.github+json' -H 'User-Agent: fnm-update' \
       ${2:+-o "$2"} "$1"
}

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
echo "==> Downloading $TAG"
fetch "https://github.com/$REPO/archive/refs/tags/$TAG.tar.gz" "$WORK/src.tar.gz" || die "download failed"

# The archive must hold one folder with FNM's installer and the expected version,
# and nothing that would extract outside it.
python3 - "$WORK/src.tar.gz" "$WORK" "$VERSION" <<'EOF' || die "the downloaded archive is not a valid FNM $VERSION release"
import re, sys, tarfile
from pathlib import Path
archive, work, version = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
with tarfile.open(archive, "r:gz") as tar:
    members = tar.getmembers()
    tops = {m.name.split("/", 1)[0] for m in members}
    if len(tops) != 1 or any(m.name.startswith("/") or ".." in Path(m.name).parts for m in members):
        sys.exit("unexpected layout")
    # Only plain files and folders (FNM has no links), so nothing can point outside.
    if any(not (m.isfile() or m.isdir()) for m in members):
        sys.exit("unexpected file type")
    if hasattr(tarfile, "data_filter"):
        tar.extractall(work / "src", filter="data")
    else:  # Python < 3.11.4: the checks above already rule out unsafe members
        tar.extractall(work / "src")
root = work / "src" / tops.pop()
for need in ("install.sh", "update.sh", "fnm/__init__.py", "pyproject.toml"):
    if not (root / need).is_file():
        sys.exit(f"missing {need}")
m = re.search(r'__version__\s*=\s*"([^"]+)"', (root / "fnm/__init__.py").read_text())
if not m or m.group(1) != version:
    sys.exit(f"version inside is {m.group(1) if m else '?'}, expected {version}")
(work / "root").write_text(str(root))
EOF
ROOT="$(cat "$WORK/root")"
chmod 0755 "$ROOT"/install.sh "$ROOT"/update.sh

echo "==> Installing FNM $VERSION"
"$ROOT/update.sh"
echo
echo "FNM $VERSION installed. What changed: $NOTES"
