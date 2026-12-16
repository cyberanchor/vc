#!/bin/bash
# 4d: lost partition table (GPT and MBR), 3 partitions each: ext4 + NTFS + FAT -> testdisk / gpart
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
for kind in gpt mbr; do
	if [ $kind = gpt ]; then d=$(dev GPTLOSS0001); lbl=gpt; else d=$(dev MBRLOSS0001); lbl=dos; fi
	mkparts "$d" $lbl; echo "== $kind original table:"; sfdisk -d "$d" | grep -E '^/dev|label' ; sfdisk -d "$d" > /tmp/table-$kind.orig
	umount /mnt/p1 /mnt/p2 /mnt/p3 2>/dev/null
	sz=$(blockdev --getsz $d)
	if [ $kind = gpt ]; then dd if=/dev/zero of=$d bs=512 count=34 status=none; dd if=/dev/zero of=$d bs=512 seek=$((sz-33)) count=33 status=none
	else dd if=/dev/zero of=$d bs=512 count=1 status=none; fi      # MBR: table lives in sector 0
	blockdev --rereadpt $d 2>/dev/null; udevadm settle
	echo "== $kind table zapped:"; lsblk $d; sfdisk -d $d 2>&1 | head -2
	[ -b "${d}1" ] && res $kind-table-really-gone FAIL || res $kind-table-really-gone PASS
	echo "== testdisk"
	if [ $kind = gpt ]; then mode=partition_gpt; else mode=partition_i386; fi
	testdisk /log /cmd $d $mode,analyze,search,write 2>&1 | tail -25
	verify $d && res testdisk-restores-$kind PASS "3 filesystems mounted, 6/6 files identical" || res testdisk-restores-$kind FAIL
	sfdisk -d $d | grep -E '^/dev' | sed 's/,\s*uuid=[^,]*//; s/name="[^"]*",\? *//' | head -4 > /tmp/table-$kind.new; grep -E '^/dev' /tmp/table-$kind.orig | sed 's/,\s*uuid=[^,]*//; s/name="[^"]*",\? *//' | head -4 > /tmp/table-$kind.o2
	diff /tmp/table-$kind.o2 /tmp/table-$kind.new >/dev/null && res $kind-table-geometry-identical PASS || { res $kind-table-geometry-identical FAIL "see diff"; diff /tmp/table-$kind.o2 /tmp/table-$kind.new; }
done
# gpart as the second tool on the MBR disk
d=$(dev MBRLOSS0001); dd if=/dev/zero of=$d bs=512 count=1 status=none; blockdev --rereadpt $d 2>/dev/null; udevadm settle
echo "== gpart guess"; gpart $d 2>&1 | tail -15
gpart $d 2>&1 | grep -c 'Primary' | sed 's/^/gpart primary guesses: /'
n=$(gpart $d 2>&1 | grep -c 'Primary'); [ "$n" -ge 3 ] && res gpart-guesses-3-partitions PASS "$n guesses" || res gpart-guesses-3-partitions FAIL "$n guesses"
