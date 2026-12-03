#!/usr/bin/env bash
# Build FNM's microSD image: Raspberry Pi OS Lite (64-bit) with FNM installed.
#
#   scripts/build-image.sh --deb dist/frostech-network-monitor_X.Y.Z_arm64.deb
#   scripts/build-image.sh --deb ... --base URL-of-a-raspios-lite-arm64.img.xz
#
# It downloads the official Raspberry Pi OS Lite arm64 image (the latest one by
# default), checks its SHA-256 against the one published next to it, grows the
# system partition, installs the package in it with apt and adds the notice that
# shows the setup code on first boot. Nothing else in the image is changed: user,
# SSH, Wi-Fi and host name are set as usual with Raspberry Pi Imager.
# Writes dist/fnm-X.Y.Z-raspios-lite-arm64.img.xz.
#
# Needs Docker on an arm64 machine (an Apple Silicon Mac, a Raspberry Pi) or
# with arm64 emulation (binfmt/QEMU); the work happens in a privileged container
# because it mounts the image's partitions.
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$HERE/dist"; DEB=""
BASE="${FNM_RASPIOS_URL:-https://downloads.raspberrypi.com/raspios_lite_arm64_latest}"
die() { echo "build-image: $*" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --deb) DEB="${2:?}"; shift ;;
    --base) BASE="${2:?}"; shift ;;
    --out) mkdir -p "${2:?}"; OUT="$(cd "$2" && pwd)"; shift ;;
    -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option $1" ;;
  esac
  shift
done

if [ -z "${FNM_IN_CONTAINER:-}" ]; then
  [ -f "$DEB" ] || die "give the arm64 package: --deb dist/frostech-network-monitor_X.Y.Z_arm64.deb"
  [[ "$(basename "$DEB")" =~ ^frostech-network-monitor_([0-9]+\.[0-9]+\.[0-9]+)_arm64\.deb$ ]] || die "$DEB is not an arm64 FNM package"
  command -v docker >/dev/null || die "Docker is needed"
  mkdir -p "$OUT/.cache"
  DEB="$(cd "$(dirname "$DEB")" && pwd)/$(basename "$DEB")"
  exec docker run --rm --privileged --platform linux/arm64 -e FNM_IN_CONTAINER=1 \
    -v "$HERE/scripts:/b/scripts:ro" -v "$HERE/packaging/image:/b/image:ro" \
    -v "$DEB:/b/$(basename "$DEB"):ro" -v "$OUT:/out" debian:trixie \
    bash /b/scripts/build-image.sh --deb "/b/$(basename "$DEB")" --base "$BASE" --out /out
fi

# ---- inside the container ------------------------------------------------
[ "$(uname -m)" = aarch64 ] || die "this container is not arm64; enable arm64 emulation in Docker"
VERSION="$(basename "$DEB" | sed -E 's/^frostech-network-monitor_([0-9.]+)_arm64\.deb$/\1/')"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends curl ca-certificates xz-utils fdisk e2fsprogs mount util-linux >/dev/null

echo "==> Raspberry Pi OS Lite arm64"
URL="$(curl -fsSIL -o /dev/null -w '%{url_effective}' "$BASE")"
NAME="$(basename "$URL")"
[[ "$NAME" =~ ^[0-9-]+-raspios-[a-z]+-arm64-lite\.img\.xz$ ]] || die "unexpected base image name: $NAME"
CACHE="$OUT/.cache/$NAME"
[ -f "$CACHE" ] || curl -fsSL --proto '=https' -o "$CACHE.part" "$URL" && { [ -f "$CACHE" ] || mv "$CACHE.part" "$CACHE"; }
WANT="$(curl -fsSL --proto '=https' "$URL.sha256" | awk '{print $1}')"
GOT="$(sha256sum "$CACHE" | awk '{print $1}')"
[ -n "$WANT" ] && [ "$WANT" = "$GOT" ] || { rm -f "$CACHE"; die "SHA-256 of $NAME does not match the published one"; }
echo "    $NAME (SHA-256 checked)"

IMG=/work/fnm.img
mkdir -p /work
echo "==> Unpacking and growing the system partition by 1 GiB"
xz -dc -T0 "$CACHE" > "$IMG"
truncate -s +1G "$IMG"
echo ", +" | sfdisk --no-reread --no-tell-kernel -q -N 2 "$IMG"
part() { sfdisk -d "$IMG" | awk -v p="$IMG$1" '$1 == p { gsub(/[^0-9 ]/, " ", $0); split($0, a, " "); print a[2], a[3] }'; }
read -r BOOT_START BOOT_SIZE <<<"$(part 1)"
read -r ROOT_START ROOT_SIZE <<<"$(part 2)"
LROOT="$(losetup -f --show -o $((ROOT_START * 512)) --sizelimit $((ROOT_SIZE * 512)) "$IMG")"
LBOOT="$(losetup -f --show -o $((BOOT_START * 512)) --sizelimit $((BOOT_SIZE * 512)) "$IMG")"
R=/work/root
cleanup() {
  set +e
  for m in "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys" "$R/boot/firmware" "$R"; do mountpoint -q "$m" && umount "$m"; done
  losetup -d "$LBOOT" "$LROOT" 2>/dev/null
}
trap cleanup EXIT
e2fsck -fy "$LROOT" >/dev/null 2>&1 || true
resize2fs "$LROOT" >/dev/null 2>&1
mkdir -p "$R"
mount "$LROOT" "$R"
mount "$LBOOT" "$R/boot/firmware"
mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"

echo "==> Installing FNM $VERSION"
cp -a "$R/etc/resolv.conf" /work/resolv.conf.orig 2>/dev/null || true
rm -f "$R/etc/resolv.conf"; cp /etc/resolv.conf "$R/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod 0755 "$R/usr/sbin/policy-rc.d"
cp "$DEB" "$R/tmp/fnm.deb"
chroot "$R" apt-get update -qq
chroot "$R" apt-get install -y -qq /tmp/fnm.deb 2>&1 | grep -E "^(Setting up frostech|Frostech|  )" || true
chroot "$R" dpkg-query -W -f='${Status}' frostech-network-monitor | grep -q ' installed$' || die "the package did not install"

# Each card makes its own setup code on first boot (fnm-web does it); the
# empty database made by the package has no account, device or secret.
rm -f "$R/var/lib/fnm/setup-code" "$R"/var/lib/fnm/*.lock "$R/var/lib/fnm/fnm.db-wal" "$R/var/lib/fnm/fnm.db-shm"
install -m 0755 /b/image/fnm-setup-notice "$R/usr/local/lib/fnm/setup-notice"
install -m 0644 /b/image/fnm-setup-notice.service /b/image/fnm-setup-notice.path "$R/etc/systemd/system/"
mkdir -p "$R/etc/systemd/system/multi-user.target.wants"
ln -sf /etc/systemd/system/fnm-setup-notice.service "$R/etc/systemd/system/multi-user.target.wants/"
ln -sf /etc/systemd/system/fnm-setup-notice.path "$R/etc/systemd/system/multi-user.target.wants/"
echo "fnm $VERSION $(date -u +%Y-%m-%d) from $NAME" > "$R/etc/fnm-image"

chroot "$R" apt-get clean
rm -f "$R/tmp/fnm.deb" "$R/usr/sbin/policy-rc.d"
rm -rf "$R/var/lib/apt/lists/"*
rm -f "$R/etc/resolv.conf"; [ -e /work/resolv.conf.orig ] || [ -L /work/resolv.conf.orig ] && cp -a /work/resolv.conf.orig "$R/etc/resolv.conf"
fstrim "$R" 2>/dev/null || true
cleanup; trap - EXIT

OUTIMG="$OUT/fnm-$VERSION-raspios-lite-arm64.img.xz"
echo "==> Compressing"
xz -T0 -6 -c "$IMG" > "$OUTIMG.part" && mv "$OUTIMG.part" "$OUTIMG"
echo "==> $OUTIMG ($(du -h "$OUTIMG" | cut -f1))"
