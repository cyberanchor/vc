#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4b: NTFS deleted files -> ntfsundelete
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev NTFSREC0001); mkntfs -Q -q -L NTFSREC "$d"; mkdir -p /mnt/n; ntfs-3g "$d" /mnt/n
cp $PAY/photo1.jpg $PAY/photo2.jpg $PAY/pic.png $PAY/doc.pdf $PAY/arch.zip /mnt/n/; sync; rm -f /mnt/n/*; sync; umount /mnt/n
ntfsundelete -s "$d" | tail -12
mkdir -p /tmp/rec-b; rm -rf /tmp/rec-b/*
ntfsundelete "$d" -u -m '*' -d /tmp/rec-b 2>&1 | tail -12
ls -l /tmp/rec-b
# ntfsundelete writes whole clusters: the recovered file is the original followed by zero padding up to the cluster size,
# so the sha256 of the whole file differs. Compare the first <original size> bytes and require the rest to be zeros.
ok=0; exact=0; n=0
for f in $FILES5; do
	n=$((n+1)); sz=$(stat -c %s "$PAY/$f"); orig=$(sha256sum < "$PAY/$f"); rec=/tmp/rec-b/$f
	[ -f "$rec" ] || { echo "  $f: not recovered"; continue; }
	[ "$(sha256sum < "$rec")" = "$orig" ] && exact=$((exact+1))
	pre=$(head -c "$sz" "$rec" | sha256sum); pad=$(tail -c +$((sz+1)) "$rec" | tr -d '\0' | wc -c)
	if [ "$pre" = "$orig" ] && [ "$pad" = 0 ]; then ok=$((ok+1)); echo "  $f: first $sz bytes identical, $(( $(stat -c %s "$rec") - sz )) bytes of zero padding"; else echo "  $f: MISMATCH"; fi
done
echo "recovered: $ok/$n identical up to zero padding; $exact/$n byte-exact"
[ "$ok" = "$n" ] && res ntfsundelete-recovers-all PASS "$ok/$n identical (sha256 of the original-size prefix); $exact/$n byte-exact because ntfsundelete pads to the cluster size" || res ntfsundelete-recovers-all FAIL "$ok/$n"
