#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# Guest side of mkdisks.py: build the test disks. ext4 and NTFS stay MOUNTED on purpose;
# the host kills the VM (SIGKILL) afterwards, which leaves a dirty ext4 journal and a dirty NTFS flag.
# shellcheck source=common.sh
. /root/t/common.sh
set -x
mkdir -p /mnt/e /mnt/n /mnt/x
# ---- ext4 (dirty journal) ---------------------------------------------------
d=$(dev EXT4DIRTY1); mkfs.ext4 -q -L EXT4DIRTY "$d"; mount "$d" /mnt/e
dd if=/dev/urandom of=/mnt/e/a.bin bs=1M count=8 status=none; sync
dd if=/dev/urandom of=/mnt/e/b.bin bs=1M count=4 status=none      # not synced: dirty
# ---- NTFS (stays mounted; the host then sets VOLUME_IS_DIRTY by hand, see lib/ntfsdirty.py: neither driver left it set after the kill) ----
d=$(dev NTFSDIRTY1); mkntfs -Q -q -L NTFSDIRTY "$d"; ntfs-3g "$d" /mnt/n
dd if=/dev/urandom of=/mnt/n/a.bin bs=1M count=8 status=none; sync
# ---- FAT32 ------------------------------------------------------------------
d=$(dev FAT32DISK1); mkfs.vfat -F 32 -n FAT32DISK "$d" >/dev/null; mount "$d" /mnt/x
dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x
# ---- swap partition (GPT type swap) + a data partition ------------------------
d=$(dev SWAPDISK01); printf 'label: gpt\n,64M,S\n,,L\n' | sfdisk -q "$d"; udevadm settle
mkswap -q "${d}1"; mkfs.ext4 -q "${d}2"
# ---- LVM ----------------------------------------------------------------------
d=$(dev LVMDISK001); pvcreate -q -ff -y "$d"; vgcreate -q vgtest "$d"; lvcreate -q -y -L 32M -n lvtest vgtest
mkfs.ext4 -q /dev/vgtest/lvtest; mount /dev/vgtest/lvtest /mnt/x; dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x
vgchange -an vgtest
# ---- md RAID1 (2 disks) -------------------------------------------------------
d1=$(dev MDDISK0001); d2=$(dev MDDISK0002)
for d in $d1 $d2; do printf 'label: dos\n,,fd\n' | sfdisk -q "$d"; done; udevadm settle
mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 --run --force "${d1}1" "${d2}1" >/dev/null 2>&1 <<<y
mkfs.ext4 -q /dev/md0; mount /dev/md0 /mnt/x; dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x
cat /proc/mdstat; sleep 3; mdadm --wait /dev/md0 2>/dev/null; mdadm --stop /dev/md0
# ---- LUKS2 --------------------------------------------------------------------
d=$(dev LUKSDISK001); printf '%s' "$PW" | cryptsetup luksFormat -q --type luks2 --pbkdf pbkdf2 --pbkdf-force-iterations 1000 "$d" -
printf '%s' "$PW" | cryptsetup open "$d" lx -; mkfs.ext4 -q /dev/mapper/lx; mount /dev/mapper/lx /mnt/x
dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x; cryptsetup close lx
# ---- VeraCrypt ------------------------------------------------------------------
d=$(dev VCDISK00001)
printf '%s\n' "$PW" | veracrypt -t --non-interactive --stdin --create "$d" --volume-type=normal --encryption=AES --hash=SHA-512 --pim=0 \
   --filesystem=ext4 --quick --random-source=/dev/urandom
# ---- NVMe ------------------------------------------------------------------------
d=$(dev NVMEDISK001); printf 'label: gpt\n,,L\n' | sfdisk -q "$d"; udevadm settle; mkfs.ext4 -q "${d}p1"
mount "${d}p1" /mnt/x; dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x
# ---- SD card ---------------------------------------------------------------------
mkfs.vfat -F 32 -n SDCARD /dev/mmcblk0 >/dev/null; mount /dev/mmcblk0 /mnt/x
dd if=/dev/urandom of=/mnt/x/a.bin bs=1M count=4 status=none; umount /mnt/x
# ---- state report -------------------------------------------------------------------
echo "== ext4 features (needs_recovery expected):"; dumpe2fs -h "$(dev EXT4DIRTY1)" 2>/dev/null | grep -i 'features\|state'
echo "== NTFS dirty flag (expected: dirty):"; dd if="$(dev NTFSDIRTY1)" bs=1M count=2 2>/dev/null | od -An -tx1 | head -0; ntfsinfo -m "$(dev NTFSDIRTY1)" 2>&1 | grep -i 'Volume Flags'
findmnt -rno SOURCE,TARGET /mnt/e /mnt/n
sync -f /mnt/x 2>/dev/null; blockdev --flushbufs "$(dev FAT32DISK1)" "$(dev LVMDISK001)" "$(dev LUKSDISK001)" "$(dev VCDISK00001)" "$(dev NVMEDISK001)"
echo PREP-DONE-MARK
