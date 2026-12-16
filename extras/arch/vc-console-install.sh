#!/usr/bin/env bash
# vc-console-install.sh - install the official VeraCrypt console binary on Arch Linux.
# Part of vcnvme-live (extras/arch): for an Arch Linux host; the live ISO needs none of this.
#
# Takes the official generic installer veracrypt-<ver>-setup.tar.bz2 (downloads it
# when no file is given), checks its GPG signature against the pinned VeraCrypt
# key, unpacks it WITHOUT running any of the installer's shell code and installs
# only the binary as /usr/local/bin/veracrypt.
#
#   sudo ./vc-console-install.sh                      download VC_VERSION, verify, install
#   sudo ./vc-console-install.sh FILE-setup.tar.bz2   use a local file (FILE.sig must be next to it)
#   ./vc-console-install.sh --extract-only [FILE]     only put the binary into ./veracrypt
#   sudo ./vc-console-install.sh --uninstall          remove /usr/local/bin/veracrypt
#
# Environment:
#   VC_VERSION  version to download (default below)
#   VC_KEYFILE  local copy of the VeraCrypt public key (.asc), instead of a keyserver
#   VC_PREFIX   install directory (default /usr/local/bin)
set -euo pipefail
umask 022

VERSION="${VC_VERSION:-1.26.31}"
PREFIX="${VC_PREFIX:-/usr/local/bin}"
# VeraCrypt Team signing key (2018, supersedes 0x54DDD393)
FPR=5069A233D55A0EEB174A5FC3821ACD02680D16DE
KEYSERVER=hkps://keyserver.ubuntu.com

die()  { printf 'error: %s\n' "$*" >&2; exit 1; }
info() { printf '==> %s\n' "$*"; }

usage() { sed -n '2,/^set /{/^set /!p}' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

need_root() { [ "$(id -u)" -eq 0 ] || die "run as root (sudo $0 $*)"; }

# --- arguments --------------------------------------------------------------
MODE=install
FILE=
while [ $# -gt 0 ]; do
	case $1 in
		-h|--help)      usage 0 ;;
		--extract-only) MODE=extract ;;
		--uninstall)    MODE=uninstall ;;
		-*)             usage 1 ;;
		*)  [ -z "$FILE" ] || usage 1; FILE=$1 ;;
	esac
	shift
done

if [ "$MODE" = uninstall ]; then
	need_root --uninstall
	if mount | grep -q veracrypt_aux_mnt; then
		die "dismount all VeraCrypt volumes first (veracrypt -t -d)"
	fi
	rm -f -- "$PREFIX/veracrypt"
	info "removed $PREFIX/veracrypt"
	exit 0
fi

[ "$MODE" = install ] && need_root

case $(uname -m) in
	x86_64)      VARIANT=console-x64 ;;
	i686|i586)   VARIANT=console-x86 ;;
	*) die "no official generic console build for $(uname -m) (only x86_64/i686)" ;;
esac

for c in tar bzip2 gzip gpg md5sum truncate; do
	command -v "$c" >/dev/null || die "missing command: $c"
done

ORIG_PWD=$PWD
WORK=$(mktemp -d "${TMPDIR:-/tmp}/vc-console.XXXXXX")
trap 'rm -rf -- "$WORK"' EXIT
chmod 700 "$WORK"

# --- 1. get the tarball and its signature -----------------------------------
if [ -z "$FILE" ]; then
	command -v curl >/dev/null || die "missing command: curl"
	URL="https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_${VERSION}"
	NAME="veracrypt-${VERSION}-setup.tar.bz2"
	info "downloading $NAME"
	for f in "$NAME" "$NAME.sig"; do
		curl -fsSL --proto '=https' --tlsv1.2 --retry 3 -o "$WORK/$f" "$URL/$f" \
			|| die "download failed: $URL/$f"
	done
	FILE="$WORK/$NAME"
else
	[ -f "$FILE" ]     || die "no such file: $FILE"
	[ -f "$FILE.sig" ] || die "signature not found: $FILE.sig (download it from the same release)"
	FILE=$(cd "$(dirname -- "$FILE")" && pwd)/$(basename -- "$FILE")
fi

# --- 2. GPG: the signature must come from exactly the pinned key -------------
export GNUPGHOME="$WORK/gnupg"
mkdir -m 700 "$GNUPGHOME"
if [ -n "${VC_KEYFILE:-}" ]; then
	gpg --batch --quiet --import "$VC_KEYFILE" || die "cannot import $VC_KEYFILE"
else
	info "fetching key $FPR from $KEYSERVER"
	gpg --batch --quiet --keyserver "$KEYSERVER" --recv-keys "$FPR" \
		|| die "cannot fetch the key; set VC_KEYFILE to a local copy"
fi
STATUS=$(gpg --batch --status-fd 1 --verify "$FILE.sig" "$FILE" 2>/dev/null) \
	|| die "BAD SIGNATURE: $FILE"
SIGNER=$(printf '%s\n' "$STATUS" | awk '$2 == "VALIDSIG" { print $NF }')
[ "$SIGNER" = "$FPR" ] || die "signed by an unexpected key: ${SIGNER:-none}"
info "good signature from VeraCrypt key $FPR"

# --- 3. outer tar.bz2 -> makeself installer ----------------------------------
MEMBER=$(tar -tjf "$FILE" | grep -E "^(\./)?veracrypt-[0-9.]+-setup-${VARIANT}\$" | head -n 1) \
	|| die "no *-setup-${VARIANT} in $FILE"
tar -xjf "$FILE" -C "$WORK" "$MEMBER"
MS="$WORK/$MEMBER"

# --- 4. makeself -> embedded tar.gz (header read as text, never executed) ----
hdr() { head -n 800 "$MS" | sed -n "s/^$1=\"\\([0-9a-f]*\\)\"\$/\\1/p" | head -n 1; }
SKIP=$(hdr skip); SIZE=$(hdr filesizes); MD5=$(hdr MD5)
[ -n "$SKIP" ] && [ -n "$SIZE" ] || die "unrecognised makeself header in $MEMBER"
OFFSET=$(head -n "$SKIP" "$MS" | wc -c)
tail -c "+$((OFFSET + 1))" "$MS" > "$WORK/payload.tgz"
[ "$(stat -c %s "$WORK/payload.tgz")" -ge "$SIZE" ] || die "makeself payload is truncated"
truncate -s "$SIZE" "$WORK/payload.tgz"
if [ -n "$MD5" ] && [ "$MD5" != 00000000000000000000000000000000 ]; then
	echo "$MD5  $WORK/payload.tgz" | md5sum -c --status - || die "makeself MD5 mismatch"
fi

# --- 5. inner installer script -> package tar.gz ------------------------------
INNER=$(tar -tzf "$WORK/payload.tgz" | grep -E '^(\./)?veracrypt_install_console_[a-z0-9]+\.sh$' | head -n 1) \
	|| die "installer script not found in the makeself payload"
tar -xzOf "$WORK/payload.tgz" "$INNER" > "$WORK/inner.sh"
START=$(head -n 20 "$WORK/inner.sh" | sed -n 's/^PACKAGE_START=\([0-9]*\)$/\1/p')
PKGVER=$(head -n 20 "$WORK/inner.sh" | sed -n 's/^VERSION=\([0-9.]*\)$/\1/p')
[ -n "$START" ] || die "PACKAGE_START not found in $INNER"
tail -n "+$START" "$WORK/inner.sh" > "$WORK/pkg.tar.gz"

# --- 6. take only usr/bin/veracrypt (must be a regular file) -----------------
BIN=$(tar -tvzf "$WORK/pkg.tar.gz" | awk '$1 ~ /^-/ && $NF ~ /^(\.\/)?usr\/bin\/veracrypt$/ { print $NF }')
[ -n "$BIN" ] || die "usr/bin/veracrypt not found in the package"
mkdir "$WORK/out"
tar -xzf "$WORK/pkg.tar.gz" -C "$WORK/out" --no-same-owner --no-same-permissions "$BIN"
NEW="$WORK/out/$BIN"
[ "$(head -c 4 "$NEW" | od -An -c | tr -d ' ')" = '177ELF' ] || die "extracted file is not an ELF binary"
chmod 755 "$NEW"
info "unpacked VeraCrypt ${PKGVER:-?} console binary ($(stat -c %s "$NEW") bytes)"

if [ "$MODE" = extract ]; then
	cp -f -- "$NEW" "$ORIG_PWD/veracrypt"
	info "saved as $ORIG_PWD/veracrypt"
	echo "runtime needs: fuse2 (libfuse.so.2), device-mapper (dmsetup); optional: pcsclite"
	exit 0
fi

# --- 7. runtime dependencies (Arch) -------------------------------------------
if command -v pacman >/dev/null; then
	MISSING=
	for p in fuse2 device-mapper; do pacman -Qq "$p" >/dev/null 2>&1 || MISSING="$MISSING $p"; done
	if [ -n "$MISSING" ]; then
		info "installing dependencies:$MISSING"
		# shellcheck disable=SC2086
		pacman -S --needed $MISSING || die "pacman failed"
	fi
	if pacman -Qq veracrypt >/dev/null 2>&1; then
		echo "note: the pacman package 'veracrypt' (GUI) is installed too; $PREFIX comes first in PATH." >&2
		echo "      remove it with 'pacman -R veracrypt' if you want only the console build." >&2
	fi
else
	echo "warning: pacman not found; make sure libfuse.so.2 and dmsetup are installed" >&2
fi

# --- 8. check that it runs, then install atomically --------------------------
GOT=$("$NEW" --text --version 2>&1) || die "binary does not run: $GOT"
case $GOT in "VeraCrypt $PKGVER"*) ;; *) die "unexpected version output: $GOT" ;; esac

install -d -m 755 "$PREFIX"
install -m 755 -o root -g root "$NEW" "$PREFIX/.veracrypt.new"
mv -f -- "$PREFIX/.veracrypt.new" "$PREFIX/veracrypt"
command -v restorecon >/dev/null && restorecon "$PREFIX/veracrypt" 2>/dev/null || true

info "installed $PREFIX/veracrypt: $("$PREFIX/veracrypt" --text --version)"
case ":$PATH:" in *":$PREFIX:"*) ;; *) echo "note: $PREFIX is not in PATH" >&2 ;; esac
