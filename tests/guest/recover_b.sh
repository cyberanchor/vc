#!/bin/bash
# 4b: NTFS deleted files -> ntfsundelete
. /root/t/common.sh
d=$(dev NTFSREC0001); mkntfs -Q -q -L NTFSREC "$d"; mkdir -p /mnt/n; ntfs-3g "$d" /mnt/n
cp $PAY/photo1.jpg $PAY/photo2.jpg $PAY/pic.png $PAY/doc.pdf $PAY/arch.zip /mnt/n/; sync; rm -f /mnt/n/*; sync; umount /mnt/n
ntfsundelete -s "$d" | tail -12
mkdir -p /tmp/rec-b; rm -rf /tmp/rec-b/*
ntfsundelete "$d" -u -m '*' -d /tmp/rec-b 2>&1 | tail -12
ls -l /tmp/rec-b
r=$(count_recovered /tmp/rec-b $FILES5); echo "recovered (sha256-identical) $r"
[ "${r%/*}" = "${r#*/}" ] && res ntfsundelete-recovers-all PASS "$r" || res ntfsundelete-recovers-all FAIL "$r"
