#!/bin/bash
# build.sh - build the VCNVME Live ISO in containers (podman or docker). One command.
#
# Usage and options: build.sh --help
#   Needs a Linux host with podman or docker (rootful docker or podman allowing --privileged)
#   and internet access for the build. Nothing is installed on the host.
#   Run it from any directory: all paths are derived from the location of this script.
#
# Steps: build the live-build container image -> fetch + GPG-verify the VeraCrypt .deb
# -> `lb build` in a privileged container (downloads are cached in out/cache) -> out/vcnvme-live-VERSION-amd64.iso
#    + .sha256 + .packages (package manifest) + .build.log.
#
# One source of truth for our helper scripts: ../tools (vcnvme, diskaudit, sdinfo, rescue-help,
# disk-rw) is copied into the image; the manual (../README.md) is shipped as
# /usr/share/vcnvme-live/veracrypt-manual.md.
#
# Exit codes:
#   0  success
#   1  bad option, no container engine, or any build step failed
set -euo pipefail

readonly PROG=build.sh
ISO_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
readonly ISO_DIR
readonly REPO_DIR=${ISO_DIR%/*}
readonly TOOLS_DIR=$REPO_DIR/tools
readonly TOOLS=(vcnvme diskaudit sdinfo rescue-help disk-rw)
VERSION=$(<"$ISO_DIR/VERSION")
readonly VERSION

die() { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }

usage() {
	cat <<'EOF'
build.sh - build the VCNVME Live ISO in containers (podman or docker).

Usage: build.sh [--engine podman|docker] [--out DIR] [--keep-work] [--no-fetch]
  --engine E    container engine (default: podman, else docker)
  --out DIR     output directory (default: iso/out next to this script)
  --keep-work   keep the work directory DIR/work after the build
  --no-fetch    do not download the VeraCrypt .deb (it must already be in the work config)
  -h, --help    this text
EOF
}

# pick_engine: podman if present, else docker
pick_engine() {
	if command -v podman >/dev/null; then echo podman
	elif command -v docker >/dev/null; then echo docker
	else die "need podman or docker"; fi
}

# prepare_work WORK OUT: the live-build tree (auto/, config/, our tools, docs, patch) in WORK
prepare_work() {
	local work=$1 out=$2 inc t
	rm -rf "$work"; mkdir -p "$work"
	# live-build hard-links cached packages, so the cache must live on the same file system as the work dir
	[ -d "$out/cache" ] && mv "$out/cache" "$work/cache"
	cp -a "$ISO_DIR/live-build/auto" "$ISO_DIR/live-build/config" "$work/"
	# The modes of everything that lands in the image must not depend on the umask of the checkout:
	# directories 0755, files 0644, files with an execute bit 0755; /root is private as in Debian.
	chmod -R u=rwX,g=rX,o=rX "$work/auto" "$work/config"
	inc=$work/config/includes.chroot_after_packages
	chmod 0700 "$inc/root"
	mkdir -p "$inc/usr/local/sbin" "$inc/usr/share/vcnvme-live"
	for t in "${TOOLS[@]}"; do
		install -m 0755 "$TOOLS_DIR/$t" "$inc/usr/local/sbin/$t"
	done
	install -m 0644 "$REPO_DIR/README.md" "$inc/usr/share/vcnvme-live/veracrypt-manual.md"
	echo "$VERSION" > "$inc/usr/share/vcnvme-live/VERSION"
	install -m 0644 "$ISO_DIR/patches/live-boot-media-only.sed" "$inc/usr/share/vcnvme-live/"
}

main() {
	local engine='' out=$ISO_DIR/out keep=0 fetch=1 img work name iso
	local -a isos manifests
	while [ $# -gt 0 ]; do
		case $1 in
			--engine) engine=${2:?--engine needs a value}; shift 2 ;;
			--out) out=$(readlink -m -- "${2:?--out needs a directory}"); shift 2 ;;
			--keep-work) keep=1; shift ;;
			--no-fetch) fetch=0; shift ;;
			-h|--help) usage; exit 0 ;;
			*) usage >&2; die "unknown option: $1" ;;
		esac
	done
	[ -n "$engine" ] || engine=$(pick_engine)
	img=${VCNVME_LB_IMAGE:-vcnvme-live-lb}
	work=$out/work
	mkdir -p "$out"
	echo "==> engine: $engine, version $VERSION, output: $out"

	echo "==> building container image $img"
	"$engine" build -q -t "$img" -f "$ISO_DIR/live-build/Containerfile" "$ISO_DIR/live-build"

	echo "==> preparing work directory"
	prepare_work "$work" "$out"

	if [ "$fetch" = 1 ]; then
		echo "==> fetching and verifying VeraCrypt"
		"$engine" run --rm -v "$ISO_DIR/scripts:/scripts:ro,Z" -v "$work/config:/cfg:Z" "$img" \
			/scripts/fetch-verify-veracrypt.sh /cfg/packages.chroot
	fi

	echo "==> lb config + lb build (privileged container; this takes a while)"
	"$engine" run --rm --privileged -v "$work:/b:Z" -w /b "$img" bash -c 'set -e; lb config; lb build'

	rm -rf "$out/cache"; [ -d "$work/cache" ] && cp -a "$work/cache" "$out/cache"
	isos=("$work"/*.iso)
	[ -f "${isos[0]}" ] || die "lb build produced no ISO in $work"
	iso=${isos[0]}
	name=vcnvme-live-$VERSION-amd64
	cp "$iso" "$out/$name.iso"
	(cd "$out" && sha256sum "$name.iso" > "$name.iso.sha256")
	manifests=("$work"/*.packages)
	if [ -f "${manifests[0]}" ]; then cp "${manifests[0]}" "$out/$name.packages"; fi
	cp "$work/build.log" "$out/$name.build.log" 2>/dev/null || true
	[ "$keep" = 1 ] || rm -rf "$work"
	echo "==> done:"; ls -l "$out/$name".*
}

main "$@"
