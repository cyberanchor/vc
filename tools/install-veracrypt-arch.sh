#!/usr/bin/env bash
# install-veracrypt-arch.sh - install the official VeraCrypt console binary on Arch Linux.
#
# For an Arch Linux host (the live ISO needs none of this: it ships the console
# binary already). One self-contained script: copy it anywhere.
#
# Takes the official generic installer veracrypt-<ver>-setup.tar.bz2 (downloads it
# when no file is given), checks its GPG signature against the pinned VeraCrypt
# key, unpacks it WITHOUT running any of the installer's shell code and installs
# only the binary as /usr/local/bin/veracrypt.
#
# Usage and options: install-veracrypt-arch.sh --help
#
# Environment:
#   VC_VERSION  VeraCrypt version to download (default below)
#   VC_KEYFILE  local copy of the VeraCrypt public key (.asc), instead of a keyserver
#   VC_PREFIX   install directory (default /usr/local/bin)
#
# Exit codes:
#   0  success
#   1  usage error or any failure (download, signature, unpacking, installation)
set -euo pipefail
umask 022

readonly PROG=install-veracrypt-arch.sh
readonly VERSION=1.1.0

readonly VC_VER="${VC_VERSION:-1.26.31}"
readonly PREFIX="${VC_PREFIX:-/usr/local/bin}"
# VeraCrypt Team signing key (2018, supersedes 0x54DDD393)
readonly FPR=5069A233D55A0EEB174A5FC3821ACD02680D16DE
readonly KEYSERVER=hkps://keyserver.ubuntu.com

die()  { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }
warn() { printf '%s: warning: %s\n' "$PROG" "$*" >&2; }
info() { printf '==> %s\n' "$*"; }

usage() {
	cat <<'EOF'
install-veracrypt-arch.sh - install the official VeraCrypt console binary on Arch Linux.

Takes the official generic installer veracrypt-<ver>-setup.tar.bz2 (downloads it
when no file is given), checks its GPG signature against the pinned VeraCrypt
key, unpacks it WITHOUT running any of the installer's shell code and installs
only the binary as /usr/local/bin/veracrypt.

  sudo ./install-veracrypt-arch.sh                      download VC_VERSION, verify, install
  sudo ./install-veracrypt-arch.sh FILE-setup.tar.bz2   use a local file (FILE.sig must be next to it)
  ./install-veracrypt-arch.sh --extract-only [FILE]     only put the binary into ./veracrypt
  sudo ./install-veracrypt-arch.sh --uninstall          remove /usr/local/bin/veracrypt
  ./install-veracrypt-arch.sh --help | --version

Environment:
  VC_VERSION  version to download (default 1.26.31)
  VC_KEYFILE  local copy of the VeraCrypt public key (.asc), instead of a keyserver
  VC_PREFIX   install directory (default /usr/local/bin)
EOF
}

need_root() { [ "$(id -u)" -eq 0 ] || die "run as root (sudo $0 $*)"; }

# Work area (removed on exit), the build variant and the unpacked binary; set by main() and the steps below.
WORK=''
VARIANT=''
BINARY=''
PKG_VERSION=''

# ---- 1. get the tarball and its signature -----------------------------------
# fetch_tarball FILE: prints the path of the tarball (downloads it when FILE is empty)
fetch_tarball() {
	local file=$1 url name f
	if [ -z "$file" ]; then
		command -v curl >/dev/null || die "missing command: curl"
		url="https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_${VC_VER}"
		name="veracrypt-${VC_VER}-setup.tar.bz2"
		info "downloading $name" >&2
		for f in "$name" "$name.sig"; do
			curl -fsSL --proto '=https' --tlsv1.2 --retry 3 -o "$WORK/$f" "$url/$f" \
				|| die "download failed: $url/$f"
		done
		echo "$WORK/$name"
	else
		[ -f "$file" ]     || die "no such file: $file"
		[ -f "$file.sig" ] || die "signature not found: $file.sig (download it from the same release)"
		echo "$(cd "$(dirname -- "$file")" && pwd)/$(basename -- "$file")"
	fi
}

# ---- 2. GPG: the signature must come from exactly the pinned key -------------
verify_signature() {
	local file=$1 status signer
	export GNUPGHOME="$WORK/gnupg"
	mkdir -m 700 "$GNUPGHOME"
	if [ -n "${VC_KEYFILE:-}" ]; then
		gpg --batch --quiet --import "$VC_KEYFILE" || die "cannot import $VC_KEYFILE"
	else
		info "fetching key $FPR from $KEYSERVER"
		gpg --batch --quiet --keyserver "$KEYSERVER" --recv-keys "$FPR" \
			|| die "cannot fetch the key; set VC_KEYFILE to a local copy"
	fi
	status=$(gpg --batch --status-fd 1 --verify "$file.sig" "$file" 2>/dev/null) \
		|| die "BAD SIGNATURE: $file"
	signer=$(printf '%s\n' "$status" | awk '$2 == "VALIDSIG" { print $NF }')
	[ "$signer" = "$FPR" ] || die "signed by an unexpected key: ${signer:-none}"
	info "good signature from VeraCrypt key $FPR"
}

# makeself_header FILE KEY: value of KEY="hex" in the first 800 lines of the makeself header
makeself_header() { head -n 800 "$1" | sed -n "s/^$2=\"\\([0-9a-f]*\\)\"\$/\\1/p" | head -n 1; }

# ---- 3-6. tar.bz2 -> makeself installer -> embedded tar.gz -> the binary -----
# extract_binary FILE: unpacks only usr/bin/veracrypt (never runs installer code) into BINARY
extract_binary() {
	local file=$1 member makeself skip size md5 offset inner start bin
	# outer tar.bz2 -> makeself installer
	member=$(tar -tjf "$file" | grep -E "^(\./)?veracrypt-[0-9.]+-setup-${VARIANT}\$" | head -n 1) \
		|| die "no *-setup-${VARIANT} in $file"
	tar -xjf "$file" -C "$WORK" "$member"
	makeself="$WORK/$member"

	# makeself -> embedded tar.gz (header read as text, never executed)
	skip=$(makeself_header "$makeself" skip); size=$(makeself_header "$makeself" filesizes); md5=$(makeself_header "$makeself" MD5)
	if [ -z "$skip" ] || [ -z "$size" ]; then die "unrecognised makeself header in $member"; fi
	offset=$(head -n "$skip" "$makeself" | wc -c)
	tail -c "+$((offset + 1))" "$makeself" > "$WORK/payload.tgz"
	[ "$(stat -c %s "$WORK/payload.tgz")" -ge "$size" ] || die "makeself payload is truncated"
	truncate -s "$size" "$WORK/payload.tgz"
	if [ -n "$md5" ] && [ "$md5" != 00000000000000000000000000000000 ]; then
		echo "$md5  $WORK/payload.tgz" | md5sum -c --status - || die "makeself MD5 mismatch"
	fi

	# inner installer script -> package tar.gz
	inner=$(tar -tzf "$WORK/payload.tgz" | grep -E '^(\./)?veracrypt_install_console_[a-z0-9]+\.sh$' | head -n 1) \
		|| die "installer script not found in the makeself payload"
	tar -xzOf "$WORK/payload.tgz" "$inner" > "$WORK/inner.sh"
	start=$(head -n 20 "$WORK/inner.sh" | sed -n 's/^PACKAGE_START=\([0-9]*\)$/\1/p')
	PKG_VERSION=$(head -n 20 "$WORK/inner.sh" | sed -n 's/^VERSION=\([0-9.]*\)$/\1/p')
	[ -n "$start" ] || die "PACKAGE_START not found in $inner"
	tail -n "+$start" "$WORK/inner.sh" > "$WORK/pkg.tar.gz"

	# take only usr/bin/veracrypt (must be a regular file)
	bin=$(tar -tvzf "$WORK/pkg.tar.gz" | awk '$1 ~ /^-/ && $NF ~ /^(\.\/)?usr\/bin\/veracrypt$/ { print $NF }')
	[ -n "$bin" ] || die "usr/bin/veracrypt not found in the package"
	mkdir "$WORK/out"
	tar -xzf "$WORK/pkg.tar.gz" -C "$WORK/out" --no-same-owner --no-same-permissions "$bin"
	BINARY="$WORK/out/$bin"
	[ "$(head -c 4 "$BINARY" | od -An -c | tr -d ' ')" = '177ELF' ] || die "extracted file is not an ELF binary"
	chmod 755 "$BINARY"
	info "unpacked VeraCrypt ${PKG_VERSION:-?} console binary ($(stat -c %s "$BINARY") bytes)"
}

# ---- 7. runtime dependencies (Arch) -------------------------------------------
install_dependencies() {
	local missing='' p
	if command -v pacman >/dev/null; then
		for p in fuse2 device-mapper; do pacman -Qq "$p" >/dev/null 2>&1 || missing="$missing $p"; done
		if [ -n "$missing" ]; then
			info "installing dependencies:$missing"
			# shellcheck disable=SC2086  # the package list is deliberately split into words
			pacman -S --needed $missing || die "pacman failed"
		fi
		if pacman -Qq veracrypt >/dev/null 2>&1; then
			warn "the pacman package 'veracrypt' (GUI) is installed too; $PREFIX comes first in PATH (remove it with 'pacman -R veracrypt' if you want only the console build)"
		fi
	else
		warn "pacman not found; make sure libfuse.so.2 and dmsetup are installed"
	fi
}

# ---- 8. check that it runs, then install atomically --------------------------
install_binary() {
	local got
	got=$("$BINARY" --text --version 2>&1) || die "binary does not run: $got"
	case $got in "VeraCrypt $PKG_VERSION"*) ;; *) die "unexpected version output: $got" ;; esac

	install -d -m 755 "$PREFIX"
	install -m 755 -o root -g root "$BINARY" "$PREFIX/.veracrypt.new"
	mv -f -- "$PREFIX/.veracrypt.new" "$PREFIX/veracrypt"
	if command -v restorecon >/dev/null; then restorecon "$PREFIX/veracrypt" 2>/dev/null || true; fi

	info "installed $PREFIX/veracrypt: $("$PREFIX/veracrypt" --text --version)"
	case ":$PATH:" in *":$PREFIX:"*) ;; *) warn "$PREFIX is not in PATH" ;; esac
}

uninstall() {
	need_root --uninstall
	if grep -q veracrypt_aux_mnt /proc/mounts; then
		die "unmount all VeraCrypt volumes first (veracrypt -t -u)"
	fi
	rm -f -- "$PREFIX/veracrypt"
	info "removed $PREFIX/veracrypt"
}

main() {
	local mode=install file='' tarball c orig_pwd=$PWD
	while [ $# -gt 0 ]; do
		case $1 in
			-h|--help)      usage; exit 0 ;;
			--version)      echo "$PROG $VERSION"; exit 0 ;;
			--extract-only) mode=extract ;;
			--uninstall)    mode=uninstall ;;
			-*)             usage >&2; exit 1 ;;
			*)  [ -z "$file" ] || { usage >&2; exit 1; }; file=$1 ;;
		esac
		shift
	done

	if [ "$mode" = uninstall ]; then uninstall; exit 0; fi
	[ "$mode" = install ] && need_root

	case $(uname -m) in
		x86_64)      VARIANT=console-x64 ;;
		i686|i586)   VARIANT=console-x86 ;;
		*) die "no official generic console build for $(uname -m) (only x86_64/i686)" ;;
	esac

	for c in tar bzip2 gzip gpg md5sum truncate; do
		command -v "$c" >/dev/null || die "missing command: $c"
	done

	WORK=$(mktemp -d "${TMPDIR:-/tmp}/vc-console.XXXXXX")
	trap 'rm -rf -- "$WORK"' EXIT
	chmod 700 "$WORK"

	tarball=$(fetch_tarball "$file")
	verify_signature "$tarball"
	extract_binary "$tarball"

	if [ "$mode" = extract ]; then
		cp -f -- "$BINARY" "$orig_pwd/veracrypt"
		info "saved as $orig_pwd/veracrypt"
		echo "runtime needs: fuse2 (libfuse.so.2), device-mapper (dmsetup); optional: pcsclite"
		exit 0
	fi
	install_dependencies
	install_binary
}

main "$@"
