#!/bin/bash
# run-tests.sh - the full test suite of the ISO, including every negative control.
#
# Usage: tests/run-tests.sh ISO [LOGDIR]     (needs podman or docker and /dev/kvm)
#   ISO     the ISO under test
#   LOGDIR  raw logs (default: iso/out/test-logs)
#
# Everything runs inside the test container (tests/container/Containerfile); the host only needs the
# container engine and /dev/kvm. Run it from any directory.
#
# Environment:
#   ENGINE              container engine (default: podman, else docker)
#   VCNVME_QEMU_IMAGE   tag of the test image (default vcnvme-live-qemu)
#   WORK                scratch directory for disk images (default: a new mktemp dir under /var/tmp)
#   TMO                 timeout in seconds of one test (default 3600)
#
# Exit codes: 0 when the script itself ran through (per-test PASS/FAIL is in the logs, see
# tests/summarize.py); 1 on a usage error.
set -uo pipefail

readonly PROG=run-tests.sh
ISO_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
readonly ISO_DIR

die() { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }

usage() {
	cat <<'EOT'
Usage: tests/run-tests.sh ISO [LOGDIR]     (needs podman or docker and /dev/kvm)
  ISO     the ISO under test
  LOGDIR  raw logs (default: iso/out/test-logs)
Environment: ENGINE, VCNVME_QEMU_IMAGE, WORK, TMO (see the header of this script).
EOT
}

case ${1:-} in
	-h|--help) usage; exit 0 ;;
	"") usage >&2; exit 1 ;;
esac
# relative ISO and LOGDIR arguments are taken relative to the caller's directory
ISO=$(readlink -f "$1")
[ -f "$ISO" ] || die "no such ISO: $1"
LOGS=$(readlink -m "${2:-$ISO_DIR/out/test-logs}")
cd "$ISO_DIR" || die "cannot enter $ISO_DIR"
ENGINE=${ENGINE:-$(command -v podman >/dev/null && echo podman || echo docker)}
IMG=${VCNVME_QEMU_IMAGE:-vcnvme-live-qemu}
WORK=${WORK:-$(mktemp -d /var/tmp/vcnvme-test.XXXXXX)}
mkdir -p "$LOGS" "$WORK"
"$ENGINE" build -q -t "$IMG" -f tests/container/Containerfile tests/container >/dev/null

# container_run [ENV=VALUE...] -- LOGFILE COMMAND...: run COMMAND in the test container, stdout+stderr to LOGFILE
container_run() {
	local -a env=()
	while [ "$1" != -- ]; do env+=(-e "$1"); shift; done
	shift
	local logfile=$1; shift
	"$ENGINE" run --rm --device /dev/kvm "${env[@]}" -v "$WORK:/w:Z" -v "$PWD/tests:/t:ro,Z" -v "$LOGS:/logs:Z" "$IMG" "$@" > "$logfile" 2>&1
}

# run LOGNAME SCRIPT ARGS...: one test (SCRIPT is relative to tests/)
run() {
	local name=$1; shift
	echo "=== $name"
	container_run -- "$LOGS/$name.stdout" timeout "${TMO:-3600}" python3 -I "/t/$1" "${@:2}"
	echo "    exit $?"
}

# neg LOGNAME CHECK SCRIPT ARGS...: negative control. ONE check is inverted (VCTEST_BREAK) and the run
# stops right after it (VCTEST_STOP_AFTER); the run must report FAIL for exactly that check.
neg() {
	local name=$1 check=$2; shift 2
	echo "=== $name (deliberately broken: $check)"
	container_run "VCTEST_BREAK=$check" "VCTEST_STOP_AFTER=$check" -- "$LOGS/$name.stdout" timeout 3600 python3 -I "/t/$1" "${@:2}"
	echo "    exit $? (expected 1)"
	if grep -qE "^$check +FAIL" "$LOGS/$name.stdout"; then
		echo "    negative control OK: '$check' reported FAIL"
	else
		echo "    NEGATIVE CONTROL DID NOT FAIL"
	fi
}

# in_container LOGNAME COMMAND: a shell command inside the test container (the ISO is /w/iso.iso there)
in_container() {
	local name=$1; shift
	container_run -- "$LOGS/$name.log" bash -c "$*"
}

cp "$ISO" "$WORK/iso.iso"
in_container 00-prep-iso "/t/prep-iso.sh /w/iso.iso /w"
in_container 00-payload "python3 -I /t/mkpayload.py /w/payload && cd /w && rm -rf inject && mkdir inject && cp -r payload inject/ && cp /t/guest/*.sh inject/ && tar -C inject -cf /w/inject.tar . && ls -l /w/inject.tar"

run 01-boot-bios-cd t_boot.py bios-cd /logs/01-boot-bios-cd.log
run 01-boot-bios-usb t_boot.py bios-usb /logs/01-boot-bios-usb.log
run 01-boot-uefi t_boot.py uefi /logs/01-boot-uefi.log
run 01-boot-uefi-secureboot t_boot.py uefi-sb /logs/01-boot-uefi-secureboot.log
run 01-menu-bios-entry3 t_menu.py bios-cd /logs/01-menu-bios-entry3.log /logs/screenshots 3
run 01-menu-uefi-entry3 t_menu.py uefi /logs/01-menu-uefi-entry3.log /logs/screenshots 3
run 01-menu-bios-entry2 t_menu.py bios-cd /logs/01-menu-bios-entry2.log /logs/screenshots 2
run 01-menu-uefi-entry2 t_menu.py uefi /logs/01-menu-uefi-entry2.log /logs/screenshots 2
run 02-tools t_tools.py /logs/02-tools.log
run 03-prep-disks mkdisks.py /logs/03-prep-disks.log
run 03-noharm-default t_noharm.py default /logs/03-noharm-default.log
run 03-noharm-forensic t_noharm.py forensic /logs/03-noharm-forensic.log
for s in a b c d e f g h i; do run "04$s-recover" t_recover.py "/logs/04$s-recover.log" "$s"; done
run 05-vcnvme t_vcnvme.py /logs/05-vcnvme.log

# negative controls: every group must be able to fail
neg 06-negative-boot root-autologin-uid0 t_boot.py bios-cd /logs/06-negative-boot.log
neg 06-negative-menu grub.cfg-has-exactly-3-entries t_menu.py uefi /logs/06-negative-menu.log /logs/screenshots 3
neg 06-negative-tools tool:ddrescue t_tools.py /logs/06-negative-tools.log
neg 06-negative-noharm-forensic forensic-write-fails t_noharm.py forensic /logs/06-negative-noharm-forensic.log
run 06-negative-noharm-poison t_noharm.py default /logs/06-negative-noharm-poison.log poison
neg 06-negative-recover a:photorec-sd-recovers-all t_recover.py /logs/06-negative-recover.log a
neg 06-negative-diskaudit i:diskaudit-refuses-report-on-audited-disk t_recover.py /logs/06-negative-diskaudit.log i
neg 06-negative-vcnvme refuse-live-medium t_vcnvme.py /logs/06-negative-vcnvme.log
echo "logs in $LOGS"
