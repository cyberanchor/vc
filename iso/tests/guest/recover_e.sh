#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4e: ddrescue on a device with unreadable sectors (dm error target)
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev BADSRC00001); S=$(blockdev --getsz $d); B0=100000; BL=256
dd if=/dev/urandom of=$d bs=1M count=128 status=none; sync
printf '0 %d linear %s 0\n%d %d error\n%d %d linear %s %d\n' $B0 $d $B0 $BL $((B0+BL)) $((S-B0-BL)) $d $((B0+BL)) | dmsetup create badsrc
dmsetup table badsrc; dd if=/dev/mapper/badsrc of=/dev/null bs=512 skip=$B0 count=1 2>&1 | tail -1
mkdir -p /tmp/e; rm -f /tmp/e/*
ddrescue -f -b 512 /dev/mapper/badsrc /tmp/e/out.img /tmp/e/map.txt 2>&1 | tail -8
ddrescue -f -b 512 -d -r2 /dev/mapper/badsrc /tmp/e/out.img /tmp/e/map.txt 2>&1 | tail -6
echo "--- mapfile:"; grep -v '^#' /tmp/e/map.txt
bad=""; while read -r pos size st; do [ "$st" = "-" ] && bad+="$((pos))+$((size)) "; done < <(grep -v '^#' /tmp/e/map.txt | tail -n +2); bad=${bad% }; echo "bad ranges: $bad"
exp="$((B0*512))+$((BL*512))"
[ "$bad" = "$exp" ] && res ddrescue-mapfile-marks-exact-bad-range PASS "$bad" || res ddrescue-mapfile-marks-exact-bad-range FAIL "got '$bad' expected '$exp'"
n=$(grep -v '^#' /tmp/e/map.txt | tail -n +2 | awk '$3=="+"' | wc -l); echo "good ranges: $n"
a=$(head -c $((B0*512)) $d | sha256sum | cut -d' ' -f1); b=$(head -c $((B0*512)) /tmp/e/out.img | sha256sum | cut -d' ' -f1)
c=$(tail -c +$(( (B0+BL)*512+1 )) $d | sha256sum | cut -d' ' -f1); e=$(tail -c +$(( (B0+BL)*512+1 )) /tmp/e/out.img | sha256sum | cut -d' ' -f1)
[ "$a" = "$b" ] && [ "$c" = "$e" ] && res ddrescue-good-data-hashes-match PASS "before and after the bad range" || res ddrescue-good-data-hashes-match FAIL
[ "$(stat -c %s /tmp/e/out.img)" = "$((S*512))" ] && res ddrescue-copy-complete-size PASS || res ddrescue-copy-complete-size FAIL
dmsetup remove badsrc
