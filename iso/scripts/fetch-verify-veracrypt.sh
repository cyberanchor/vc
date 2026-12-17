#!/bin/bash
# fetch-verify-veracrypt.sh - download the official VeraCrypt console .deb and verify it with GnuPG.
#
# Usage and options: fetch-verify-veracrypt.sh --help
# Needs: bash, curl, gnupg (run inside the build container; build.sh does that).
#
# Trust anchor: the VeraCrypt release key, fingerprint
#   5069A233D55A0EEB174A5FC3821ACD02680D16DE
# Both the .deb and the published sha256 list must carry a valid signature
# by exactly that primary key, and the .deb must match the signed sha256.
#
# Exit codes:
#   0  the .deb was downloaded, verified and copied to OUTDIR
#   1  download failure, bad signature, sha256 mismatch or usage error
set -euo pipefail

readonly PROG=fetch-verify-veracrypt.sh
readonly VC_VER=1.26.31
readonly FPR=5069A233D55A0EEB174A5FC3821ACD02680D16DE
readonly BASE=https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_$VC_VER
readonly DEB=veracrypt-console-$VC_VER-Debian-13-amd64.deb
readonly SUMS=veracrypt-$VC_VER-sha256sum.txt

# Temporary directories, removed by the EXIT trap (global: the trap runs after main() has returned).
WORK_DIR=''
GNUPG_DIR=''

die() { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }

usage() {
	cat <<'EOT'
fetch-verify-veracrypt.sh - download the official VeraCrypt console .deb and verify it with GnuPG.

Usage: fetch-verify-veracrypt.sh [OUTDIR]   (default: live-build/config/packages.chroot next to this script)
       fetch-verify-veracrypt.sh --help
EOT
}

main() {
	local outdir last want have f
	case ${1:-} in
		-h|--help) usage; exit 0 ;;
		-*) usage >&2; die "unknown option: $1" ;;
	esac
	outdir=$(readlink -m -- "${1:-$(dirname "$0")/../live-build/config/packages.chroot}")   # absolute: the script changes directory
	WORK_DIR=$(mktemp -d); GNUPG_DIR=$(mktemp -d); chmod 700 "$GNUPG_DIR"
	export GNUPGHOME=$GNUPG_DIR
	trap 'rm -rf "$WORK_DIR" "$GNUPG_DIR"' EXIT
	cd "$WORK_DIR"
	for f in "$DEB" "$DEB.sig" "$SUMS" "$SUMS.sig"; do curl -fsSL -O "$BASE/$f"; done
	gpg --batch --keyserver hkps://keyserver.ubuntu.com --recv-keys "$FPR"
	for f in "$DEB" "$SUMS"; do
		last=$(gpg --batch --status-fd 1 --verify "$f.sig" "$f" 2>/dev/null | awk '/VALIDSIG/{print $NF}')
		[ "$last" = "$FPR" ] || die "BAD SIGNATURE for $f (got '$last')"
		echo "OK VALIDSIG primary=$last for $f"
	done
	want=$(grep -F "$DEB" "$SUMS" | tr -d '\r\357\273\277' | awk '{print tolower($1)}')
	have=$(sha256sum "$DEB" | awk '{print $1}')
	if [ -z "$want" ] || [ "$want" != "$have" ]; then die "SHA256 MISMATCH"; fi
	echo "OK sha256 $have"
	# live-build only accepts local packages named *_all.deb / *_amd64.deb
	mkdir -p "$outdir"
	cp "$DEB" "$outdir/veracrypt-console_1.26.31-1~deb13-1_amd64.deb"
}

main "$@"
