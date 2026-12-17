#!/bin/bash
# Full test suite. usage: tests/run-tests.sh ISO [LOGDIR]   (needs podman or docker and /dev/kvm)
# Everything runs inside the test container; raw logs go to LOGDIR (default ./out/test-logs).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
ISO=$(readlink -f "${1:?usage: run-tests.sh ISO [LOGDIR]}")
LOGS=$(readlink -m "${2:-out/test-logs}")
ENGINE=${ENGINE:-$(command -v podman >/dev/null && echo podman || echo docker)}
IMG=${VCNVME_QEMU_IMAGE:-vcnvme-live-qemu}
WORK=${WORK:-$(mktemp -d /var/tmp/vcnvme-test.XXXXXX)}
mkdir -p "$LOGS" "$WORK"
"$ENGINE" build -q -t "$IMG" -f tests/container/Containerfile tests/container >/dev/null
run() {   # run LOGNAME script args...    (script path relative to tests/)
	local name=$1; shift
	echo "=== $name"
	"$ENGINE" run --rm --device /dev/kvm -v "$WORK:/w:Z" -v "$PWD/tests:/t:ro,Z" -v "$LOGS:/logs:Z" "$IMG" \
		timeout "${TMO:-3600}" python3 -I "/t/$1" "${@:2}" > "$LOGS/$name.stdout" 2>&1
	local rc=$?; echo "    exit $rc"; return 0
}
neg() {   # neg LOGNAME CHECK script args...   negative control: invert ONE check (VCTEST_BREAK) and stop after it; the run must report FAIL
	local name=$1 chk=$2; shift 2
	echo "=== $name (deliberately broken: $chk)"
	"$ENGINE" run --rm --device /dev/kvm -e VCTEST_BREAK="$chk" -e VCTEST_STOP_AFTER="$chk" -v "$WORK:/w:Z" -v "$PWD/tests:/t:ro,Z" -v "$LOGS:/logs:Z" "$IMG" \
		timeout 3600 python3 -I "/t/$1" "${@:2}" > "$LOGS/$name.stdout" 2>&1
	local rc=$?; echo "    exit $rc (expected 1)"
	grep -E "^$chk +FAIL" "$LOGS/$name.stdout" > /dev/null && echo "    negative control OK: '$chk' reported FAIL" || echo "    NEGATIVE CONTROL DID NOT FAIL"
}
sh_in() {  # sh_in LOGNAME command...  (shell command inside the container)
	local name=$1; shift
	"$ENGINE" run --rm --device /dev/kvm -v "$WORK:/w:Z" -v "$PWD/tests:/t:ro,Z" -v "$ISO:/w/iso.iso:ro,Z" -v "$LOGS:/logs:Z" "$IMG" bash -c "$*" > "$LOGS/$name.log" 2>&1
}
cp "$ISO" "$WORK/iso.iso"
sh_in 00-prep-iso "/t/prep-iso.sh /w/iso.iso /w"
sh_in 00-payload "python3 -I /t/mkpayload.py /w/payload && cd /w && rm -rf inject && mkdir inject && cp -r payload inject/ && cp /t/guest/*.sh inject/ && tar -C inject -cf /w/inject.tar . && ls -l /w/inject.tar"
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
