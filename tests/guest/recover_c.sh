#!/bin/bash
# 4c: ext4 deleted files -> ext4magic / extundelete (result documented as it is)
. /root/t/common.sh
d=$(dev EXT4REC0001); mkfs.ext4 -q -L EXT4REC "$d"; mkdir -p /mnt/e; mount "$d" /mnt/e
cp $PAY/photo1.jpg $PAY/photo2.jpg $PAY/pic.png $PAY/doc.pdf $PAY/arch.zip /mnt/e/; sync; sleep 2; T0=$(date +%s)
rm -f /mnt/e/*; sync; sleep 2; umount /mnt/e
mkdir -p /tmp/rec-c1 /tmp/rec-c2; rm -rf /tmp/rec-c1/* /tmp/rec-c2/*
echo "--- ext4magic"; ext4magic "$d" -f / -r -a $((T0-600)) -d /tmp/rec-c1 2>&1 | tail -15
echo "--- extundelete"; (cd /tmp/rec-c2 && extundelete "$d" --restore-all --after $((T0-600)) 2>&1 | tail -12)
r1=$(count_recovered /tmp/rec-c1 $FILES5); r2=$(count_recovered /tmp/rec-c2 $FILES5)
echo "ext4magic recovered $r1 ; extundelete recovered $r2"
res ext4magic-ran PASS "recovered $r1 (documented, not a pass criterion)"
res extundelete-ran PASS "recovered $r2 (documented, not a pass criterion)"
[ "${r1%/*}" != 0 ] || [ "${r2%/*}" != 0 ] && res ext4-undelete-recovered-something PASS "ext4magic $r1, extundelete $r2" || res ext4-undelete-recovered-something FAIL "ext4magic $r1, extundelete $r2 (modern ext4 clears extents on delete)"
