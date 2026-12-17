#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012,SC2002  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails); cat file | cmd reads better in one-liners
# 4g: f3write/f3read on a small fs; f3probe --destructive on a real small disk and on a fake-capacity disk (dm zero tail)
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev F3FS0000001); mkfs.vfat -F 32 $d >/dev/null; mkdir -p /mnt/f3; mount $d /mnt/f3
f3write /mnt/f3 2>&1 | tail -6; f3read /mnt/f3 2>&1 | tail -9 | tee /tmp/f3read.out; umount /mnt/f3
grep -q 'Data OK: ' /tmp/f3read.out && grep -qE 'Data LOST: 0.00 Byte' /tmp/f3read.out && res f3write-f3read-genuine-disk PASS "$(grep 'Data OK' /tmp/f3read.out)" || res f3write-f3read-genuine-disk FAIL "$(cat /tmp/f3read.out | tr '\n' ' ')"
d=$(dev F3PROBE00001); sz=$(blockdev --getsize64 $d)
f3probe --destructive --time-ops $d 2>&1 | tee /tmp/f3probe.out
grep -q 'Good news: The device .* is the real thing' /tmp/f3probe.out && res f3probe-genuine-disk-is-real PASS "$(grep -E 'Usable|Real size' /tmp/f3probe.out | tr -s ' ' | tr '\n' ';')" || res f3probe-genuine-disk-is-real FAIL
# fake: 64M real + 192M "zero" target => claims 256M
h=$((sz/512)); printf '0 %d linear %s 0\n%d %d zero\n' $h $d $h $((h*3)) | dmsetup create fakecard
f3probe --destructive --time-ops /dev/mapper/fakecard 2>&1 | tee /tmp/f3probe2.out
grep -qiE 'Bad news|counterfeit|fake' /tmp/f3probe2.out && res f3probe-detects-fake-capacity PASS "$(grep -iE 'Real size|Announced size' /tmp/f3probe2.out | tr -s ' ' | tr '\n' ';')" || res f3probe-detects-fake-capacity FAIL
dmsetup remove fakecard 2>/dev/null
