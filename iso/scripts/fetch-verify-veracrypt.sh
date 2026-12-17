#!/bin/bash
# Download the official VeraCrypt console .deb and verify it with GnuPG.
# Usage: fetch-verify-veracrypt.sh [OUTDIR]   (default: live-build/config/packages.chroot)
# Needs: bash, curl, gnupg (run inside the build container; build.sh does that).
#
# Trust anchor: the VeraCrypt release key, fingerprint
#   5069A233D55A0EEB174A5FC3821ACD02680D16DE
# Both the .deb and the published sha256 list must carry a valid signature
# by exactly that primary key, and the .deb must match the signed sha256.
set -euo pipefail
OUT="${1:-$(dirname "$0")/../live-build/config/packages.chroot}"
V=1.26.31
FPR=5069A233D55A0EEB174A5FC3821ACD02680D16DE
BASE=https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_$V
DEB=veracrypt-console-$V-Debian-13-amd64.deb
SUMS=veracrypt-$V-sha256sum.txt
W=$(mktemp -d); GNUPGHOME=$(mktemp -d); export GNUPGHOME; chmod 700 "$GNUPGHOME"
trap 'rm -rf "$W" "$GNUPGHOME"' EXIT
cd "$W"
for f in "$DEB" "$DEB.sig" "$SUMS" "$SUMS.sig"; do curl -fsSL -O "$BASE/$f"; done
gpg --batch --keyserver hkps://keyserver.ubuntu.com --recv-keys "$FPR"
for f in "$DEB" "$SUMS"; do
	last=$(gpg --batch --status-fd 1 --verify "$f.sig" "$f" 2>/dev/null | awk '/VALIDSIG/{print $NF}')
	[ "$last" = "$FPR" ] || { echo "BAD SIGNATURE for $f (got '$last')"; exit 1; }
	echo "OK VALIDSIG primary=$last for $f"
done
want=$(grep -F "$DEB" "$SUMS" | tr -d '\r\357\273\277' | awk '{print tolower($1)}')
have=$(sha256sum "$DEB" | awk '{print $1}')
[ -n "$want" ] && [ "$want" = "$have" ] || { echo "SHA256 MISMATCH"; exit 1; }
echo "OK sha256 $have"
# live-build only accepts local packages named *_all.deb / *_amd64.deb
mkdir -p "$OUT"
cp "$DEB" "$OUT/veracrypt-console_1.26.31-1~deb13-1_amd64.deb"
