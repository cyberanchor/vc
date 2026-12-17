#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4d: lost partition table (GPT and MBR), 3 partitions each: ext4 + NTFS + FAT -> testdisk / gpart
# shellcheck source=common.sh
. /root/t/common.sh
mkparts() {  # mkparts DISK gpt|dos
	local d=$1 lbl=$2
	if [ "$lbl" = gpt ]; then printf 'label: gpt\n,48M,L\n,48M,0FC63DAF-8483-4772-8E79-3D69D8477DE4\n,,U\n' | sfdisk -q "$d" >/dev/null 2>&1
	else printf 'label: dos\n,48M,83\n,48M,7\n,,c\n' | sfdisk -q "$d" >/dev/null 2>&1; fi
	udevadm settle; sleep 1
	local p=$d; [[ $d == *nvme* ]] && p=${d}p
	mkfs.ext4 -q "${p}1"; mkntfs -Q -q "${p}2"; mkfs.vfat -F 32 "${p}3" >/dev/null
	mkdir -p /mnt/p1 /mnt/p2 /mnt/p3
	mount "${p}1" /mnt/p1; ntfs-3g "${p}2" /mnt/p2; mount "${p}3" /mnt/p3
	cp $PAY/photo1.jpg $PAY/notes.txt /mnt/p1/; cp $PAY/photo2.jpg $PAY/doc.pdf /mnt/p2/; cp $PAY/pic.png $PAY/arch.zip /mnt/p3/
	sync; umount /mnt/p1 /mnt/p2 /mnt/p3
}
verify() {   # verify DISK -> 0 when the 3 filesystems mount and files hash identically
	local d=$1 p=$1 ok=0; [[ $d == *nvme* ]] && p=${d}p
	blockdev --rereadpt "$d" 2>/dev/null; udevadm settle; sleep 1
	[ -b "${p}3" ] || { echo "partition ${p}3 missing"; return 1; }
	mount -o ro,noload "${p}1" /mnt/p1 && mount -t ntfs3 -o ro "${p}2" /mnt/p2 || mount -t ntfs-3g -o ro "${p}2" /mnt/p2; mount -o ro "${p}3" /mnt/p3
	for pair in p1/photo1.jpg p1/notes.txt p2/photo2.jpg p2/doc.pdf p3/pic.png p3/arch.zip; do
		f=${pair#*/}; a=$(sha256sum /mnt/$pair | cut -d' ' -f1); b=$(sha256sum $PAY/$f | cut -d' ' -f1)
		[ "$a" = "$b" ] && echo "  $pair identical" || { echo "  $pair DIFFERENT"; ok=1; }
	done
	umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null; return $ok
}
wipe_gpt_primary() { dd if=/dev/zero of="$1" bs=512 count=34 status=none; }
wipe_gpt_both() { local sz; sz=$(blockdev --getsz "$1"); dd if=/dev/zero of="$1" bs=512 count=34 status=none; dd if=/dev/zero of="$1" bs=512 seek=$((sz-33)) count=33 status=none; }
wipe_mbr() { dd if=/dev/zero of="$1" bs=512 count=1 status=none; }
rescan() { blockdev --rereadpt "$1" 2>/dev/null; udevadm settle; sleep 1; }
geom() { sfdisk -d "$1" 2>/dev/null | grep -E '^/dev' | sed -E 's/,? *(uuid|name)="?[^,]*"?//g; s/ *: */:/' | sed -E 's#^/dev/[a-z0-9]+([0-9]):#p\1:#'; }
# attempt NAME DISK LABEL WIPE-FN RESTORE-COMMAND: build 3 partitions + files, wipe, restore, verify mounts + hashes + table geometry
attempt() {
	local name=$1 d=$2 lbl=$3 wipe=$4 restore=$5 before after
	umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null
	wipefs -a -q "$d" 2>/dev/null; dd if=/dev/zero of="$d" bs=1M count=2 status=none; rescan "$d"
	mkparts "$d" $lbl; before=$(geom "$d"); echo "== $name: original table:"; echo "$before"
	umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null
	$wipe "$d"; rescan "$d"
	echo "== $name: table zapped:"; lsblk -no NAME "$d" | tr '\n' ' '; echo
	[ -b "${d}1" ] && res "$name-table-really-gone" FAIL || res "$name-table-really-gone" PASS
	echo "== $name: restore: $restore"
	eval "$restore" 2>&1 | tail -20
	rescan "$d"; after=$(geom "$d")
	if verify "$d"; then res "$name-restores-filesystems-and-files" PASS "3 filesystems mounted, 6/6 files sha256-identical"; else res "$name-restores-filesystems-and-files" FAIL "tool did not recover a usable table"; fi
	if [ "$before" = "$after" ]; then res "$name-table-geometry-identical" PASS; else res "$name-table-geometry-identical" FAIL "before: $(echo $before | tr '\n' ' ') after: $(echo $after | tr '\n' ' ')"; fi
}
G=$(dev GPTLOSS0001); M=$(dev MBRLOSS0001)
# 1. GPT, only the primary table wiped: gdisk loads the backup copy at the end of the disk; answer 1 = 'Use current GPT' (the backup), then write.
#    (sgdisk -e does NOT do this: it kept the broken main table and wrote nothing - first attempt of this test)
attempt gpt-primary-wiped-gdisk "$G" gpt wipe_gpt_primary "printf '1\\nw\\ny\\n' | gdisk $G"
# 2. MBR wiped: gpart guesses the table from the filesystems and writes it (-W)
attempt mbr-gpart "$M" dos wipe_mbr "timeout 300 gpart -W $M $M"
# 3. testdisk non-interactive (/cmd) 'analyze,search,write'; its quick-search evidence is printed, the pass criterion is a restored table
twrite() {   # twrite NAME DISK LABEL WIPE-FN TESTDISK-MODE : testdisk /cmd search+write; does the table come back?
	local name=$1 d=$2 lbl=$3 wipe=$4 mode=$5
	umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null; wipefs -a -q "$d" 2>/dev/null; dd if=/dev/zero of="$d" bs=1M count=2 status=none; rescan "$d"
	mkparts "$d" $lbl; umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null; $wipe "$d"; rescan "$d"
	rm -f /root/testdisk.log
	yes '' | timeout 120 testdisk /log /cmd "$d" $mode,analyze,search,write >/tmp/td.out 2>&1
	echo "== $name: testdisk quick-search evidence (partition lines of its own log):"
	grep -aE 'ext4|NTFS|FAT32|Linux filesys|MS Data|No partition' /root/testdisk.log | grep -av 'recover_EXT2' | sort | uniq -c | head -12
	rescan "$d"
	if verify "$d"; then res "$name-testdisk-cmd-write-restores-table" PASS; else res "$name-testdisk-cmd-write-restores-table" FAIL "'write' after 'search' did not store the found partitions (testdisk 7.2 /cmd: 'No partition found or selected for recovery')"; fi
}
twrite gpt-both-wiped "$G" gpt wipe_gpt_both partition_gpt
twrite mbr-wiped "$M" dos wipe_mbr partition_i386
