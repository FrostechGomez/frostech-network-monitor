#!/usr/bin/env bash
# Sign an FNM release, on the maintainer's computer (never in CI).
#
#   scripts/sign-release.sh v0.7.0            sign; leaves the files in ./dist
#   scripts/sign-release.sh v0.7.0 --upload   and attach them to the GitHub release
#
# The tag must already be pushed. It downloads the archive GitHub serves for the
# tag (the same one fnm-update downloads), checks it, writes the manifest of its
# files, signs it with the release key (FNM_SIGNING_KEY, by default
# ~/.ssh/fnm-release; ssh-keygen asks for its passphrase) and checks the
# signature with deploy/release-signers exactly as a Pi would.
#
# Then it builds the .deb packages from that same checked code
# (scripts/build-deb.sh, with Docker on a Mac), signs each one and checks it.
# FNM_NO_DEB=1 skips the packages. FNM_IMAGE=1 also builds the microSD image
# from the arm64 package (scripts/build-image.sh) and signs it.
set -euo pipefail

REPO="${FNM_REPO:-FrostechGomez/frostech-network-monitor}"
KEY="${FNM_SIGNING_KEY:-$HOME/.ssh/fnm-release}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
RELEASE_PY="$HERE/deploy/fnm-release.py"
SIGNERS="$HERE/deploy/release-signers"

die() { echo "sign-release: $*" >&2; exit 1; }

TAG="${1:-}"; UPLOAD=false
[ "${2:-}" = "--upload" ] && UPLOAD=true
[[ "$TAG" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]] || die "usage: scripts/sign-release.sh vX.Y.Z [--upload]"
VERSION="${BASH_REMATCH[1]}"
[ -f "$KEY" ] || die "no signing key at $KEY (create it: see docs/13-releases.md)"
command -v ssh-keygen >/dev/null || die "ssh-keygen is needed"
$UPLOAD && { command -v gh >/dev/null || die "gh is needed for --upload"; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
echo "==> Downloading $TAG as fnm-update will"
curl --proto '=https' --tlsv1.2 -fsSL "https://github.com/$REPO/archive/refs/tags/$TAG.tar.gz" -o "$WORK/src.tar.gz" \
  || die "could not download $TAG (is the tag pushed?)"
python3 -I "$RELEASE_PY" check "$WORK/src.tar.gz" "$WORK" "$VERSION" || die "$TAG is not a valid FNM $VERSION release"
ROOT="$(cat "$WORK/root")"

OUT="$HERE/dist"
mkdir -p "$OUT"
M="$OUT/fnm-$VERSION.manifest"
python3 -I "$RELEASE_PY" manifest "$ROOT" "$VERSION" > "$M"
echo "==> Signing $(($(wc -l < "$M") - 2)) files with $KEY"
rm -f "$M.sig"
ssh-keygen -q -Y sign -f "$KEY" -n fnm-release "$M"
python3 -I "$RELEASE_PY" verify "$ROOT" "$VERSION" "$M" "$M.sig" "$SIGNERS" \
  || die "the signature does not check with deploy/release-signers (is this key listed there?)"
echo "==> Signed and checked: $M and $M.sig"
FILES=("$M" "$M.sig")

if [ -z "${FNM_NO_DEB:-}" ]; then
  echo "==> Building the .deb packages from $TAG"
  "$HERE/scripts/build-deb.sh" --source "$ROOT" --out "$OUT"
  for ARCH in arm64 amd64 armhf; do
    DEB="$OUT/frostech-network-monitor_${VERSION}_${ARCH}.deb"
    rm -f "$DEB.sig"
    ssh-keygen -q -Y sign -f "$KEY" -n fnm-release "$DEB"
    python3 -I "$RELEASE_PY" verify-deb "$DEB" "$VERSION" "$ARCH" "$DEB.sig" "$SIGNERS" \
      || die "the signature of $DEB does not check with deploy/release-signers"
    FILES+=("$DEB" "$DEB.sig")
  done
  echo "==> Packages signed and checked"
fi

if [ -n "${FNM_IMAGE:-}" ]; then
  [ -z "${FNM_NO_DEB:-}" ] || die "FNM_IMAGE needs the packages (do not set FNM_NO_DEB)"
  echo "==> Building the microSD image"
  "$HERE/scripts/build-image.sh" --deb "$OUT/frostech-network-monitor_${VERSION}_arm64.deb" --out "$OUT"
  IMAGE="$OUT/fnm-$VERSION-raspios-lite-arm64.img.xz"
  rm -f "$IMAGE.sig"
  ssh-keygen -q -Y sign -f "$KEY" -n fnm-release "$IMAGE"
  ssh-keygen -Y verify -f "$SIGNERS" -I fnm-release -n fnm-release -s "$IMAGE.sig" < "$IMAGE" >/dev/null \
    || die "the signature of $IMAGE does not check with deploy/release-signers"
  FILES+=("$IMAGE" "$IMAGE.sig")
  echo "==> Image signed and checked"
fi

if $UPLOAD; then
  gh release upload "$TAG" "${FILES[@]}" --clobber --repo "$REPO"
  echo "==> Attached to the $TAG release"
fi
