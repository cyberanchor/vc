#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4a: SD card (sdhci-pci + sd-card): sdinfo, FAT32 + payload, delete + quick reformat, photorec
# shellcheck source=common.sh
. /root/t/common.sh
sd=/dev/mmcblk0
ls -l /dev/mmcblk0* 2>&1; sdinfo; sdinfo mmcblk0 >/tmp/sdinfo.out 2>&1; echo "sdinfo rc=$?"
grep -q 'Manufacturer' /tmp/sdinfo.out && grep -q 'Product name' /tmp/sdinfo.out && grep -q 'Serial' /tmp/sdinfo.out && res sdinfo-decodes-cid PASS "$(grep -E 'Manufacturer|Product name' /tmp/sdinfo.out | tr -s ' ' | tr '\n' ';')" || res sdinfo-decodes-cid FAIL
c=$(cat /sys/block/mmcblk0/device/cid); echo "kernel CID: $c"
sdinfo --cid "$c" --csd "$(cat /sys/block/mmcblk0/device/csd)" --size "$(blockdev --getsize64 $sd)" | grep -q "CSD capacity" && res sdinfo-csd-capacity PASS "$(grep -E 'CSD capacity|Kernel size|HINT|agree' /tmp/sdinfo.out | tr -s ' ' | tr '\n' ';')" || res sdinfo-csd-capacity FAIL
mkfs.vfat -F 32 -n SDCARD $sd >/dev/null; mkdir -p /mnt/sd; mount $sd /mnt/sd
cp $PAY/photo1.jpg $PAY/photo2.jpg $PAY/pic.png $PAY/doc.pdf $PAY/arch.zip /mnt/sd/; sync; ls -l /mnt/sd
rm -f /mnt/sd/*; sync; umount /mnt/sd
mkfs.vfat -F 32 -n NEWCARD $sd >/dev/null            # quick reformat
mkdir -p /tmp/rec-a; rm -rf /tmp/rec-a/*
photorec /log /d /tmp/rec-a/ /cmd $sd partition_none,fileopt,everything,disable,jpg,enable,png,enable,pdf,enable,zip,enable,search 2>&1 | tail -15
find /tmp/rec-a -type f | head -20
r=$(count_recovered /tmp/rec-a $FILES5); echo "recovered (sha256-identical) $r"
[ "${r%/*}" = "${r#*/}" ] && res photorec-sd-recovers-all PASS "$r" || res photorec-sd-recovers-all FAIL "$r"
for o in $FILES5; do h=$(sha256sum "$PAY/$o" | cut -d' ' -f1); grep -qxF "$h" /tmp/recovered.hashes && echo "  $o: identical" || echo "  $o: NOT identical"; done
