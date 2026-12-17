#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4f: filesystems: mkfs + mount + write/read + fsck; LUKS2, VeraCrypt (2 ways), LVM, mdadm, BitLocker (no image)
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev FSTEST000001); mkdir -p /mnt/f
fscase() {   # fscase NAME MKFS-CMD MOUNT-CMD FSCK-CMD
	local n=$1 mk=$2 mt=$3 fk=$4 h1 h2
	wipefs -a -q "$d" 2>/dev/null; dd if=/dev/zero of=$d bs=1M count=4 status=none
	if ! eval "$mk" >/tmp/fs.$n.log 2>&1; then res fs-$n FAIL "mkfs failed: $(tail -2 /tmp/fs.$n.log | tr '\n' ' ')"; return; fi
	if ! eval "$mt" >>/tmp/fs.$n.log 2>&1; then res fs-$n FAIL "mount failed: $(tail -2 /tmp/fs.$n.log | tr '\n' ' ')"; return; fi
	cp $PAY/photo2.jpg /mnt/f/p.jpg; echo hello-$n > /mnt/f/h.txt; sync
	h1=$(sha256sum < $PAY/photo2.jpg); h2=$(sha256sum < /mnt/f/p.jpg)
	umount /mnt/f; eval "$mt" >>/tmp/fs.$n.log 2>&1       # remount: read back after a clean umount
	h2=$(sha256sum < /mnt/f/p.jpg); t=$(cat /mnt/f/h.txt); umount /mnt/f
	local frc=0; if [ -n "$fk" ]; then eval "$fk" >>/tmp/fs.$n.log 2>&1; frc=$?; fi
	[ $frc -eq 0 ] || { echo "--- fsck of $n exited $frc, tail of its log:"; tail -12 /tmp/fs.$n.log; }
	if [ "$h1" = "$h2" ] && [ "$t" = "hello-$n" ] && [ $frc -eq 0 ]; then res fs-$n PASS "write/read ok, fsck rc=$frc"; else res fs-$n FAIL "hash $([ "$h1" = "$h2" ] && echo ok || echo BAD) fsck rc=$frc: $(tail -2 /tmp/fs.$n.log | tr '\n' ' ')"; fi
}
fscase ext4 "mkfs.ext4 -q $d" "mount $d /mnt/f" "e2fsck -fn $d"
fscase xfs "mkfs.xfs -q -f $d" "mount $d /mnt/f" "xfs_repair -n $d"
fscase btrfs "mkfs.btrfs -q -f $d" "mount $d /mnt/f" "btrfs check --readonly $d"
fscase f2fs "mkfs.f2fs -q -f $d" "mount $d /mnt/f" "fsck.f2fs --dry-run $d"
fscase exfat "mkfs.exfat $d" "mount -t exfat $d /mnt/f" "fsck.exfat -n $d"
fscase vfat "mkfs.vfat -F 32 $d" "mount -t vfat $d /mnt/f" "fsck.vfat -n $d"
fscase ntfs-3g "mkntfs -Q -q $d" "ntfs-3g $d /mnt/f" "ntfsfix -n $d"
fscase ntfs3 "mkntfs -Q -q $d" "mount -t ntfs3 $d /mnt/f" "ntfsfix -n $d"
fscase hfsplus "mkfs.hfsplus $d" "mount -t hfsplus $d /mnt/f" "fsck.hfsplus -f $d"
fscase udf "mkudffs --media-type=hd $d" "mount -t udf $d /mnt/f" ""
fscase jfs "mkfs.jfs -q $d" "mount -t jfs $d /mnt/f" "jfs_fsck -n $d"
grep -E 'ntfs3|ntfs-3g' /proc/self/mountinfo | head -2; dmesg | grep -iE 'ntfs3' | tail -2
# ---- LUKS2 ----
printf '%s' "$PW" | cryptsetup luksFormat -q --type luks2 --pbkdf pbkdf2 --pbkdf-force-iterations 1000 $d - && printf '%s' "$PW" | cryptsetup open $d lx - && mkfs.ext4 -q /dev/mapper/lx && mount /dev/mapper/lx /mnt/f && cp $PAY/pic.png /mnt/f/ && umount /mnt/f && cryptsetup close lx \
 && printf '%s' "$PW" | cryptsetup open $d lx - && mount -o ro /dev/mapper/lx /mnt/f && [ "$(sha256sum < /mnt/f/pic.png)" = "$(sha256sum < $PAY/pic.png)" ] && res luks2-open-and-read PASS "$(cryptsetup luksDump $d | grep -m1 Version)" || res luks2-open-and-read FAIL
umount /mnt/f 2>/dev/null; cryptsetup close lx 2>/dev/null
# ---- VeraCrypt: created and opened by veracrypt, then opened by cryptsetup (tcrypt) ----
wipefs -a -q $d; dd if=/dev/zero of=$d bs=1M count=2 status=none
printf '%s\n' "$PW" | veracrypt -t --non-interactive --stdin --create $d --volume-type=normal --encryption=AES --hash=SHA-512 --pim=0 --filesystem=ext4 --quick --random-source=/dev/urandom >/tmp/vc.create.log 2>&1; tail -2 /tmp/vc.create.log
printf '%s\n' "$PW" | veracrypt -t --non-interactive --stdin --mount $d /mnt/f --pim=0 >/tmp/vc.mount.log 2>&1 && cp $PAY/pic.png /mnt/f/ && sync && veracrypt -t --non-interactive -d && echo "veracrypt wrote pic.png" || tail -3 /tmp/vc.mount.log
printf '%s\n' "$PW" | veracrypt -t --non-interactive --stdin --mount $d /mnt/f --pim=0 -m ro >/dev/null 2>&1 && [ "$(sha256sum < /mnt/f/pic.png)" = "$(sha256sum < $PAY/pic.png)" ] && res veracrypt-create-mount-read PASS || res veracrypt-create-mount-read FAIL
veracrypt -t --non-interactive -d 2>/dev/null
printf '%s' "$PW" | cryptsetup open --type tcrypt --veracrypt $d vcx - 2>/tmp/tc.err && mount -o ro /dev/mapper/vcx /mnt/f && [ "$(sha256sum < /mnt/f/pic.png)" = "$(sha256sum < $PAY/pic.png)" ] && res cryptsetup-tcrypt-veracrypt-open PASS "$(cryptsetup status vcx | grep -E 'type|cipher' | tr -s ' ' | tr '\n' ';')" || res cryptsetup-tcrypt-veracrypt-open FAIL "$(cat /tmp/tc.err)"
umount /mnt/f 2>/dev/null; cryptsetup close vcx 2>/dev/null
# ---- LVM: create, deactivate, activate by hand ----
wipefs -a -q $d; pvcreate -q -ff -y $d && vgcreate -q vgf $d && lvcreate -q -y -L 32M -n lvf vgf && mkfs.ext4 -q /dev/vgf/lvf && mount /dev/vgf/lvf /mnt/f && cp $PAY/pic.png /mnt/f/ && umount /mnt/f && vgchange -an vgf >/dev/null
lvs --noheadings -o lv_attr vgf | grep -q 'a' && echo "LV active BEFORE manual activation (unexpected)"
vgchange -ay vgf && mount -o ro /dev/vgf/lvf /mnt/f && [ "$(sha256sum < /mnt/f/pic.png)" = "$(sha256sum < $PAY/pic.png)" ] && res lvm-manual-activate-and-read PASS || res lvm-manual-activate-and-read FAIL
umount /mnt/f 2>/dev/null; vgchange -an vgf >/dev/null; vgremove -qf vgf >/dev/null; pvremove -qff -y $d >/dev/null
# ---- mdadm RAID1: create on two disks, stop, assemble by hand ----
d2=$(dev FSTEST000002); d3=$(dev FSTEST000003)
mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 --run $d2 $d3 >/dev/null 2>&1 <<<y; mkfs.ext4 -q /dev/md0 && mount /dev/md0 /mnt/f && cp $PAY/pic.png /mnt/f/ && umount /mnt/f; mdadm --wait /dev/md0 2>/dev/null; mdadm --stop /dev/md0 >/dev/null
[ ! -e /dev/md0 ] && echo "md0 gone after --stop (no auto-assembly)"
mdadm --assemble /dev/md0 $d2 $d3 >/dev/null 2>&1 && mount -o ro /dev/md0 /mnt/f && [ "$(sha256sum < /mnt/f/pic.png)" = "$(sha256sum < $PAY/pic.png)" ] && res mdadm-raid1-manual-assemble PASS "$(grep -A1 md0 /proc/mdstat | tr '\n' ' ')" || res mdadm-raid1-manual-assemble FAIL
umount /mnt/f 2>/dev/null; mdadm --stop /dev/md0 >/dev/null 2>&1; mdadm --zero-superblock $d2 $d3
# ---- BitLocker: no image available ----
cryptsetup --help | grep -q 'BITLK' && res cryptsetup-has-bitlk-support PASS "$(cryptsetup --help | grep -o 'BITLK[^,]*' | head -1)" || res cryptsetup-has-bitlk-support FAIL
wipefs -a -q $d; cryptsetup bitlkDump $d 2>&1 | head -2
cryptsetup bitlkDump $d >/dev/null 2>&1 && res bitlk-rejects-non-bitlocker FAIL "accepted a blank disk" || res bitlk-rejects-non-bitlocker PASS "blank device rejected cleanly (a real BitLocker image was not available)"
