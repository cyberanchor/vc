#!/bin/bash
# sourced by the guest-side test scripts (they run as root inside the live ISO)
# dev SERIAL -> /dev/NAME of the disk with that serial
dev() { lsblk -dno NAME,SERIAL | awk -v s="$1" '$2==s{print "/dev/"$1; exit}'; }
PW='Test-Passphrase-For-Disks-2026'; export PW
PAY=/root/t/payload
# res NAME STATUS [DETAIL]  - machine-readable result line parsed by the python driver
res() { printf 'RESULT %s %s %s\n' "$1" "$2" "${3:-}"; }
# okif NAME COMMAND...  - PASS when the command succeeds
okif() { local n=$1; shift; if "$@"; then res "$n" PASS; else res "$n" FAIL "rc=$?"; fi; }
# count_recovered DIR FILE...: how many of the named payload files have a sha256-identical copy somewhere under DIR; prints "k/N"
FILES5="photo1.jpg photo2.jpg pic.png doc.pdf arch.zip"; export FILES5
count_recovered() {
	local dir=$1 k=0 n=0 f h; shift
	find "$dir" -type f -exec sha256sum {} + 2>/dev/null | cut -d' ' -f1 | sort -u > /tmp/recovered.hashes
	for f in "$@"; do
		n=$((n+1)); h=$(sha256sum "$PAY/$f" | cut -d' ' -f1)
		if grep -qxF "$h" /tmp/recovered.hashes; then k=$((k+1)); fi
	done
	echo "$k/$n"
}
