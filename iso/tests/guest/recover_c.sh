#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4c: ext deleted files -> ext4magic / extundelete. Three filesystem variants, because the tools predate some ext4 defaults.
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev EXT4REC0001); mkdir -p /mnt/e
anyok=0; summary=
variant() {   # variant NAME "mkfs command"
	local name=$1 mk=$2 T0 r1 r2
	eval "$mk" >/tmp/c.mkfs.log 2>&1 || { echo "mkfs failed for $name"; cat /tmp/c.mkfs.log; return; }
	echo "=== variant $name: $(dumpe2fs -h $d 2>/dev/null | grep -i 'features' | cut -c1-200)"
	mount $d /mnt/e; cp $PAY/photo1.jpg $PAY/photo2.jpg $PAY/pic.png $PAY/doc.pdf $PAY/arch.zip /mnt/e/; sync; sleep 2; T0=$(date +%s)
	rm -f /mnt/e/photo1.jpg /mnt/e/photo2.jpg /mnt/e/pic.png /mnt/e/doc.pdf /mnt/e/arch.zip; sync; sleep 2; umount /mnt/e
	rm -rf /tmp/rec-c1 /tmp/rec-c2; mkdir -p /tmp/rec-c1 /tmp/rec-c2
	echo "--- ext4magic ($name)"; ext4magic "$d" -f / -r -a $((T0-600)) -d /tmp/rec-c1 2>&1 | tail -6
	echo "--- extundelete ($name)"; (cd /tmp/rec-c2 && extundelete "$d" --restore-all --after $((T0-600)) 2>&1 | tail -6)
	r1=$(count_recovered /tmp/rec-c1 $FILES5); r2=$(count_recovered /tmp/rec-c2 $FILES5)
	echo "RESULT-VARIANT $name: ext4magic recovered $r1, extundelete recovered $r2"
	summary="$summary [$name: ext4magic $r1, extundelete $r2]"
	[ "${r1%/*}" != 0 ] || [ "${r2%/*}" != 0 ] && anyok=1
}
variant ext4-default "mkfs.ext4 -q -F -L EXT4REC $d"
variant ext4-legacy-features "mkfs.ext4 -q -F -O ^metadata_csum,^64bit,^orphan_file,^metadata_csum_seed -b 4096 -I 128 $d"
variant ext3 "mkfs.ext3 -q -F $d"
res ext4magic-and-extundelete-ran PASS "$summary (documented, not a pass criterion)"
[ $anyok = 1 ] && res ext-undelete-recovered-something PASS "$summary" || res ext-undelete-recovered-something FAIL "$summary (extents are cleared on delete / tools do not support these features)"
