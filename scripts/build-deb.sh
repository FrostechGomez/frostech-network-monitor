#!/usr/bin/env bash
# Build FNM's .deb packages (arm64, amd64 and armhf) into ./dist.
#
#   scripts/build-deb.sh                     from this folder, every architecture
#   scripts/build-deb.sh --arch arm64        only one
#   scripts/build-deb.sh --source DIR        from another copy of the code (sign-release.sh
#                                            uses the tag it has just checked)
#
# Each package carries FNM and every Python dependency as wheels for Python
# 3.11 to 3.14, so installing it needs no internet: the postinst creates
# /opt/fnm/venv from them. Without dpkg-deb (e.g. on a Mac) it runs itself in
# a Debian container with Docker.
set -euo pipefail
export PIP_DISABLE_PIP_VERSION_CHECK=1

HERE="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$HERE"; OUT="$HERE/dist"; ARCHES="arm64 amd64 armhf"
PYTHONS="3.11 3.12 3.13 3.14"
PKG=frostech-network-monitor

die() { echo "build-deb: $*" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --arch) ARCHES="${2:?}"; shift ;;
    --source) SRC="$(cd "${2:?}" && pwd)"; shift ;;
    --out) mkdir -p "${2:?}"; OUT="$(cd "$2" && pwd)"; shift ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option $1" ;;
  esac
  shift
done
[ -f "$SRC/pyproject.toml" ] && [ -f "$SRC/fnm/web/static/index.html" ] || die "$SRC is not FNM's code with the built web interface"
mkdir -p "$OUT"

if ! command -v dpkg-deb >/dev/null || [ -n "${FNM_DEB_DOCKER:-}" ] && [ -z "${FNM_IN_CONTAINER:-}" ]; then
  command -v docker >/dev/null || die "needs dpkg-deb, or Docker to build in a container"
  exec docker run --rm -e FNM_IN_CONTAINER=1 -e SOURCE_DATE_EPOCH \
    -v "$HERE/scripts:/b/scripts:ro" \
    -v "$SRC:/src:ro" -v "$OUT:/out" python:3.13-slim-trixie \
    bash /b/scripts/build-deb.sh --source /src --out /out --arch "$ARCHES"
fi

VERSION="$(python3 -c 'import re,sys; print(re.search(r"^version\s*=\s*\"([^\"]+)\"", open(sys.argv[1]).read(), re.M).group(1))' "$SRC/pyproject.toml")"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "unexpected version '$VERSION' in pyproject.toml"
# The package scripts come from the code being packaged (for a release, the checked tag).
PACKAGING="$SRC/packaging/deb"
[ -f "$PACKAGING/control" ] || die "$PACKAGING/control is missing"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "==> FNM $VERSION wheel"
mkdir "$WORK/src"
cp -r "$SRC/fnm" "$SRC/pyproject.toml" "$SRC/README.md" "$SRC/LICENSE" "$WORK/src/"
find "$WORK/src" -name '__pycache__' -prune -exec rm -rf {} +
python3 -m pip wheel --quiet --no-deps --wheel-dir "$WORK/fnm-wheel" "$WORK/src"

for ARCH in $ARCHES; do
  case "$ARCH" in
    arm64) M=aarch64 ;;
    amd64) M=x86_64 ;;
    armhf) M=armv7l ;;    # 32-bit Raspberry Pi OS on a Pi 2, 3, 4 or 5
    *) die "unsupported architecture $ARCH (arm64, amd64 or armhf)" ;;
  esac
  echo "==> $ARCH: dependencies for Python $PYTHONS"
  ROOT="$WORK/$ARCH"
  WHEELS="$ROOT/opt/fnm/wheels"
  mkdir -p "$WHEELS"
  cp "$WORK"/fnm-wheel/*.whl "$WHEELS/"
  for PY in $PYTHONS; do
    python3 -m pip download --quiet --dest "$WHEELS" --only-binary=:all: \
      --python-version "$PY" --implementation cp \
      --platform "manylinux_2_28_$M" --platform "manylinux_2_17_$M" --platform "manylinux2014_$M" \
      "$WHEELS"/frostech_network_monitor-*.whl
  done

  install -D -m 0644 "$SRC/config.example.toml" "$ROOT/opt/fnm/share/config.example.toml"
  install -D -m 0755 "$SRC/deploy/fnmctl-wrapper.sh" "$ROOT/usr/local/bin/fnmctl"
  install -D -m 0755 "$SRC/deploy/fnm-backup-access.sh" "$ROOT/usr/local/sbin/fnm-backup-access"
  install -D -m 0755 "$SRC/deploy/fnm-update.sh" "$ROOT/usr/local/sbin/fnm-update"
  install -D -m 0755 "$SRC/deploy/fnm-backup-pull.sh" "$ROOT/usr/local/lib/fnm/backup-pull"
  install -D -m 0644 "$SRC/deploy/fnm-release.py" "$ROOT/usr/local/lib/fnm/release.py"
  install -D -m 0644 "$SRC/deploy/release-signers" "$ROOT/usr/local/lib/fnm/release-signers"
  for u in "$SRC"/deploy/systemd/*; do
    install -D -m 0644 "$u" "$ROOT/usr/lib/systemd/system/$(basename "$u")"
  done
  install -D -m 0644 "$SRC/LICENSE" "$ROOT/usr/share/doc/$PKG/copyright"

  mkdir -p "$ROOT/DEBIAN"
  SIZE="$(du -sk --exclude=DEBIAN "$ROOT" | cut -f1)"
  sed -e "s/@VERSION@/$VERSION/" -e "s/@ARCH@/$ARCH/" -e "s/@SIZE@/$SIZE/" "$PACKAGING/control" > "$ROOT/DEBIAN/control"
  for s in postinst prerm postrm; do install -m 0755 "$PACKAGING/$s" "$ROOT/DEBIAN/$s"; done
  (cd "$ROOT" && find . -path ./DEBIAN -prune -o -type f -print0 | sort -z | xargs -0 md5sum | sed 's| \./| |') > "$ROOT/DEBIAN/md5sums"

  DEB="$OUT/${PKG}_${VERSION}_${ARCH}.deb"
  dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$DEB" >/dev/null
  echo "==> $DEB ($(du -h "$DEB" | cut -f1), $(ls "$WHEELS" | wc -l) wheels)"
done
