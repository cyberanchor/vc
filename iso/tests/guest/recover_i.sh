#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012,SC2002  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails); cat file | cmd reads better in one-liners
# 4i: smartctl/hdparm/nvme on SATA (AHCI ide-hd) and NVMe; diskaudit sanity
# shellcheck source=common.sh
. /root/t/common.sh
s=$(dev SATADISK0001); echo "SATA disk: $s"; lsblk -o NAME,TRAN,MODEL,SERIAL $s
smartctl -a $s 2>&1 | head -30 | tee /tmp/smart-sata.out; smartctl -a $s >/dev/null 2>&1; echo "smartctl rc=$?"
grep -qiE 'SMART overall-health|SMART support is: Available|Device Model|Serial Number' /tmp/smart-sata.out && res smartctl-a-sata PASS "$(grep -E 'Serial Number|Device Model' /tmp/smart-sata.out | tr -s ' ' | tr '\n' ';')" || res smartctl-a-sata FAIL
hdparm -I $s 2>&1 | head -25 | tee /tmp/hdparm.out
grep -q 'SATADISK0001' /tmp/hdparm.out && res hdparm-I-sata PASS "serial found in identify data" || res hdparm-I-sata FAIL
n=/dev/nvme0n1; [ -b $n ] || n=$(dev NVMEDISK001)
smartctl -a ${n%n1} 2>&1 | head -25 | tee /tmp/smart-nvme.out
grep -qiE 'NVMe|Model Number' /tmp/smart-nvme.out && res smartctl-a-nvme PASS "$(grep -E 'Model Number|Serial Number' /tmp/smart-nvme.out | tr -s ' ' | tr '\n' ';')" || res smartctl-a-nvme FAIL
nvme smart-log ${n%n1} 2>&1 | head -20 | tee /tmp/nvme-smart.out
grep -q 'critical_warning' /tmp/nvme-smart.out && res nvme-smart-log PASS "$(grep -E 'critical_warning|temperature' /tmp/nvme-smart.out | tr -s ' ' | tr '\n' ';')" || res nvme-smart-log FAIL
rm -rf /tmp/aud; for x in $s $n; do diskaudit $x -o /tmp/aud > /tmp/aud.out 2>&1; echo "diskaudit $x rc=$?"; cat /tmp/aud.out | head -30; ls /tmp/aud/*/ | head -40; done
f=$(ls -d /tmp/aud/*nvme* 2>/dev/null | head -1); [ -n "$f" ] && grep -q '\[OK\]' $f/summary.txt && grep -q 'nvme-smart-log.txt' <(ls $f) && res diskaudit-nvme-summary-and-files PASS "$(grep -c '^\[' $f/summary.txt) verdict lines" || res diskaudit-nvme-summary-and-files FAIL
f=$(ls -d /tmp/aud/*-"$(basename "$s")"-* 2>/dev/null | head -1); [ -n "$f" ] && [ -s "$f/hdparm-I.txt" ] && [ -s "$f/summary.txt" ] && res diskaudit-sata-summary-and-files PASS || res diskaudit-sata-summary-and-files FAIL
grep -rEl 'refused' /tmp/aud/*/refused.txt 2>/dev/null && res diskaudit-guard-refused-nothing FAIL || res diskaudit-guard-refused-nothing PASS
# the read-only guard of diskaudit really blocks write-capable commands (unit test of guard() extracted from the installed script)
bash -c 'source <(sed -n "/^nvme_ok()/,/^run_ro()/p" /usr/local/sbin/diskaudit | sed "\$d"); bad=0
chk() { if guard "$@"; then echo "ALLOWED: $*"; bad=1; else echo "refused (good): $*"; fi; }
chk nvme format /dev/nvme0n1; chk nvme sanitize /dev/nvme0; chk nvme set-feature /dev/nvme0 -f 6 -V 1; chk nvme fw-download /dev/nvme0 -f x
chk nvme device-self-test /dev/nvme0 -s 1; chk nvme telemetry-log /dev/nvme0; chk nvme write /dev/nvme0n1; chk nvme ns-rescan /dev/nvme0
chk smartctl -t short /dev/sda; chk smartctl --test=long /dev/sda; chk smartctl -s on /dev/sda; chk smartctl -X /dev/sda; chk smartctl -o on /dev/sda
chk hdparm --security-erase p /dev/sda; chk hdparm -Y /dev/sda; chk sfdisk /dev/sda; chk blockdev --setrw /dev/sda; chk mmc writeprotect set /dev/mmcblk0
chk dd if=/dev/zero of=/dev/sda; chk wipefs -a /dev/sda; chk sg_format --format /dev/sda; chk sg_sanitize --block /dev/sda; chk udevadm trigger
for ok in "nvme smart-log /dev/nvme0" "nvme get-feature /dev/nvme0 -f 4 -H" "smartctl -x /dev/sda" "hdparm -I /dev/sda" "blkid -p /dev/sda" "sfdisk -d /dev/sda" "blockdev --getro /dev/sda" "mmc extcsd read /dev/mmcblk0"; do
  guard $ok && echo "allowed (good): $ok" || { echo "WRONGLY REFUSED: $ok"; bad=1; }; done
exit $bad' | tee /tmp/guard.out; guard_rc=${PIPESTATUS[0]}
[ "$guard_rc" = 0 ] && res diskaudit-guard-blocks-writers-allows-readers PASS "$(grep -c 'refused (good)' /tmp/guard.out) writers refused, $(grep -c 'allowed (good)' /tmp/guard.out) readers allowed" || res diskaudit-guard-blocks-writers-allows-readers FAIL "$(grep -E 'ALLOWED|WRONGLY' /tmp/guard.out | tr '\n' ' ')"
# diskaudit must refuse to write its report onto the audited disk, and still work with another -o
fd=$(dev FSTEST000002); mkdir -p /mnt/auditfs
mkfs.ext4 -q -F "$fd" >/dev/null 2>&1 && mount "$fd" /mnt/auditfs && echo "mounted $fd on /mnt/auditfs: $(findmnt -no SOURCE /mnt/auditfs)"
mkdir -p /mnt/auditfs/rep; before=$(ls /mnt/auditfs/rep | wc -l)
diskaudit "$fd" -o /mnt/auditfs/rep > /tmp/aud-refuse.out 2>&1; rc=$?; echo "diskaudit $fd -o /mnt/auditfs/rep rc=$rc"; cat /tmp/aud-refuse.out
[ "$rc" != 0 ] && grep -q 'choose another place' /tmp/aud-refuse.out && [ "$(ls /mnt/auditfs/rep | wc -l)" = "$before" ] \
  && res diskaudit-refuses-report-on-audited-disk PASS "rc=$rc, nothing written to the audited disk" \
  || res diskaudit-refuses-report-on-audited-disk FAIL "rc=$rc $(head -c 200 /tmp/aud-refuse.out | tr '\n' ' ')"
diskaudit "$fd" -o /tmp > /tmp/aud-ok.out 2>&1; rc=$?; echo "diskaudit $fd -o /tmp rc=$rc"; head -5 /tmp/aud-ok.out
d=$(ls -d /tmp/diskaudit-"$(basename "$fd")"-* 2>/dev/null | head -1)
[ "$rc" = 0 ] && [ -n "$d" ] && [ -s "$d/summary.txt" ] && res diskaudit-other-output-dir-still-works PASS "report $d" || res diskaudit-other-output-dir-still-works FAIL "rc=$rc dir=$d"
umount /mnt/auditfs
# NVMe: get-feature 0x05 (namespace-scoped) must no longer end in "Invalid Field"
gf=$(ls -d /tmp/aud/*nvme* 2>/dev/null | head -1)/nvme-get-feature.txt
sec=$(awk '/^\$ /{p=0} /^\$ .*-f 0x05/{p=1} p' "$gf" 2>/dev/null); echo "--- 0x05 section of $gf"; echo "$sec"
[ -n "$sec" ] && ! grep -qi 'Invalid Field' <<<"$sec" && res diskaudit-nvme-get-feature-0x05-no-invalid-field PASS "$(grep -vE '^\$|^\[exit' <<<"$sec" | head -2 | tr '\n' ' ')" \
  || res diskaudit-nvme-get-feature-0x05-no-invalid-field FAIL "section empty or has Invalid Field"
