#!/bin/bash
# build.sh - build the VCNVME Live ISO in containers (podman or docker). One command.
#
# Usage: ./build.sh [--engine podman|docker] [--out DIR] [--keep-work] [--no-fetch]
#   Needs a Linux host with podman or docker (rootful docker or podman allowing --privileged)
#   and internet access for the build. Nothing is installed on the host.
#
# Steps: build the live-build container image -> fetch + GPG-verify the VeraCrypt .deb
# -> `lb build` in a privileged container (downloads are cached in out/cache) -> out/vcnvme-live-VERSION-amd64.iso
#    + .sha256 + .packages (package manifest).
set -euo pipefail
cd "$(dirname "$0")"
VERSION=$(cat VERSION)
ENGINE=
OUT=$PWD/out
KEEP=0
FETCH=1
usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; }
while [ $# -gt 0 ]; do
	case $1 in
		--engine) ENGINE=${2:?}; shift 2 ;;
		--out) OUT=$(readlink -f -- "${2:?}"); shift 2 ;;
		--keep-work) KEEP=1; shift ;;
		--no-fetch) FETCH=0; shift ;;
		-h|--help) usage; exit 0 ;;
		*) echo "unknown option: $1" >&2; usage >&2; exit 1 ;;
	esac
done
if [ -z "$ENGINE" ]; then
	if command -v podman >/dev/null; then ENGINE=podman; elif command -v docker >/dev/null; then ENGINE=docker
	else echo "need podman or docker" >&2; exit 1; fi
fi
IMG=${VCNVME_LB_IMAGE:-vcnvme-live-lb}
WORK=$OUT/work
mkdir -p "$OUT"
echo "==> engine: $ENGINE, version $VERSION, output: $OUT"

echo "==> building container image $IMG"
"$ENGINE" build -q -t "$IMG" -f live-build/Containerfile live-build

echo "==> preparing work directory"
rm -rf "$WORK"; mkdir -p "$WORK"
# live-build hard-links cached packages, so the cache must live on the same file system as the work dir
[ -d "$OUT/cache" ] && mv "$OUT/cache" "$WORK/cache"
cp -a live-build/auto live-build/config "$WORK/"
mkdir -p "$WORK/config/includes.chroot_after_packages/usr/local/sbin"
for t in vcnvme diskaudit sdinfo rescue-help disk-rw; do
	install -m 0755 "src/$t" "$WORK/config/includes.chroot_after_packages/usr/local/sbin/$t"
done
mkdir -p "$WORK/config/includes.chroot_after_packages/usr/share/vcnvme-live"
install -m 0644 docs/nvme-secure-format.md "$WORK/config/includes.chroot_after_packages/usr/share/vcnvme-live/nvme-secure-format.md"
echo "$VERSION" > "$WORK/config/includes.chroot_after_packages/usr/share/vcnvme-live/VERSION"
install -m 0644 patches/live-boot-media-only.sed "$WORK/config/includes.chroot_after_packages/usr/share/vcnvme-live/"

if [ "$FETCH" = 1 ]; then
	echo "==> fetching and verifying VeraCrypt"
	"$ENGINE" run --rm -v "$PWD/scripts:/scripts:ro,Z" -v "$WORK/config:/cfg:Z" "$IMG" \
		/scripts/fetch-verify-veracrypt.sh /cfg/packages.chroot
fi

echo "==> lb config + lb build (privileged container; this takes a while)"
"$ENGINE" run --rm --privileged -v "$WORK:/b:Z" -w /b "$IMG" bash -c 'set -e; lb config; lb build'

rm -rf "$OUT/cache"; [ -d "$WORK/cache" ] && cp -a "$WORK/cache" "$OUT/cache"
iso=$(ls "$WORK"/*.iso | head -n1)
name=vcnvme-live-$VERSION-amd64
cp "$iso" "$OUT/$name.iso"
(cd "$OUT" && sha256sum "$name.iso" > "$name.iso.sha256")
pk=$(ls "$WORK"/*.packages 2>/dev/null | head -n1 || true)
if [ -n "$pk" ]; then cp "$pk" "$OUT/$name.packages"; fi
cp "$WORK/build.log" "$OUT/$name.build.log" 2>/dev/null || true
[ "$KEEP" = 1 ] || rm -rf "$WORK"
echo "==> done:"; ls -l "$OUT"/$name.*
