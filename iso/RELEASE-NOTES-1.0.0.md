# vcnvme-live 1.0.0

A minimal Debian 13 (trixie) console live ISO for **offline disk work**: recovery, audit, secure erase and VeraCrypt.
Draft of the release description (not tagged, not published).

## What it is, and for whom

vcnvme-live boots to a root console, has **no network at all** (no network drivers, no SSH, no browser) and does not touch any attached disk unless you
run a command that does. It is meant for people who have to look at, image, repair, wipe or encrypt a disk on a machine they do not want to install anything on:

- **Disk recovery**: image a failing disk (`ddrescue`, `dc3dd`, `safecopy`), recover files and partition tables (`photorec`, `testdisk`, `foremost`, `scalpel`, sleuthkit, `gdisk`).
- **Disk audit**: strictly read-only health reports (`diskaudit`), SMART/NVMe logs, SD/eMMC card inspection with a fake-capacity hint (`sdinfo`, `f3`).
- **Secure erase**: NVMe sanitize/format and TRIM with serial-number confirmation (`vcnvme`), `nwipe`, `blkdiscard`, `hdparm --security-erase`, `sg_format`.
- **VeraCrypt**: the official VeraCrypt 1.26.31 console binary and `vcnvme` to create, mount and change whole-disk volumes; the manual with every verified command is on the image
  (`/usr/share/vcnvme-live/veracrypt-manual.md`) and in the repository (README.md).

## Main features

- Console only (no desktop): root autologin on tty1-tty4 and on the serial console, no password, no SSH; US keyboard, `C.UTF-8`, UTC.
- **Do-no-harm boot**: no automount, no udisks, no swap activation, no RAID/LVM/dm-crypt auto-assembly, no fsck, no fstrim, no smartd. The live medium is found by label only
  (`live-media=/dev/disk/by-label/VCNVME_LIVE`) and a small initramfs patch removes live-boot's fall-back scan of all other disks, so no other disk is mounted at boot
  (a read-only ext4 mount would replay a dirty journal, which is a write).
- Boots on BIOS and UEFI, also with UEFI Secure Boot (Debian's signed shim and GRUB).
- 261 packages, kernel 6.12 (Debian 13), image about 173 MiB.
- Helper tools in `/usr/local/sbin`: `vcnvme`, `diskaudit`, `sdinfo`, `disk-rw`, `rescue-help`; run `rescue-help` for every tool with one example.

## Boot menu

1. **VCNVME Live (default)**
2. **VCNVME Live - load to RAM (toram)**: the medium can be removed afterwards
3. **VCNVME Live - forensic: all disks read-only**: kernel parameter `vcforensic`; every disk and partition is set read-only at the block layer when it appears,
   `disk-rw /dev/X` lifts the flag for exactly one disk

The menu waits 3 seconds.

## Tools

| Category | Tools |
|---|---|
| Imaging / rescue | ddrescue, dc3dd, dcfldd, safecopy, myrescue, pv, partclone, fsarchiver, ewf-tools |
| File / partition recovery | testdisk (photorec, fidentify), foremost, scalpel, ext4magic, extundelete, gpart, sleuthkit, ntfsundelete |
| Audit / diagnostics | smartmontools, nvme-cli, hdparm, sdparm, sg3-utils, lsscsi, mmc-utils, f3, ioping, disktype, dmidecode, pciutils, usbutils, xxd, hexedit, util-linux, e2fsprogs |
| Erase | vcnvme, nwipe, hdparm security erase, blkdiscard, sg_format / sg_sanitize |
| Filesystems and containers | ntfs-3g + ntfs3, exfatprogs, dosfstools, mtools, btrfs-progs, xfsprogs, f2fs-tools, jfsutils, hfsprogs, udftools, apfsprogs, libfsapfs-utils, lvm2, mdadm, cryptsetup (LUKS1/2, BitLocker, TrueCrypt/VeraCrypt), kpartx, parted, gdisk, fdisk, chntpw, VeraCrypt 1.26.31 |
| Shell | mc, ncdu, rsync, tmux, less, nano, vim-tiny, bash-completion, zstd, xz-utils |
| Ours | `vcnvme` 1.2.0, `diskaudit` 1.1.0, `sdinfo` 1.1.0, `disk-rw` 1.1.0, `rescue-help` 1.1.0 |

Not on the ISO: fio, magicrescue, recoverjpeg, dislocker (dependency weight; `cryptsetup --type bitlk` opens BitLocker volumes), apfs-fuse (not in Debian). Reasons: `iso/docs/TOOLS.md`.

## Safety model

- Nothing is written unless you run a command that writes. Reading tools (`blkid`, `lsblk`, `smartctl -x`, `nvme smart-log`) only read; `diskaudit` enforces that with an allow-list of
  read-only commands and refuses to write its report onto the disk it audits.
- Everything in `vcnvme` that destroys data requires typing the disk's **serial number**; busy disks (mounted, swap, in use by dm/LVM/RAID, VeraCrypt-mounted, root), partitions
  and read-only disks are refused before anything is asked.
- The forensic entry is a **software** write blocker (block-layer read-only flag). It is not a hardware write blocker; for court-grade evidence use one.
- Erase commands of other tools (`nwipe`, `blkdiscard`, `hdparm --security-erase`, `mkfs.*`, `wipefs`) do not ask. Image a failing disk before any repair.
- Details and limits: `iso/docs/SAFETY.md`.

## Verify the download

    sha256sum -c vcnvme-live-1.0.0-amd64.iso.sha256

The ISO is 181,403,648 bytes, sha256 `9dc971b2de4f3f0da26bf3e30c1514a5e53c43403654b9651b3cddeda3453fdb`. The `.packages` file lists every package and version on the image. The build is not bit-reproducible
(timestamps, package updates between builds). There is no signature besides the checksum.

## Write it to a USB stick

On Linux (check the device name twice: `lsblk -o NAME,SIZE,MODEL,SERIAL`; this erases the stick):

    dd if=vcnvme-live-1.0.0-amd64.iso of=/dev/sdX bs=4M conv=fsync status=progress

The image is a hybrid ISO (BIOS and UEFI). Booting it as a USB stick was tested in QEMU only (see below); writing it with other tools on other systems was not tested.
You can also attach the ISO as a CD or a virtual medium.

## Known issues and limitations

- **Not tested on real hardware.** Everything was tested in QEMU/KVM (SeaBIOS, OVMF, OVMF Secure Boot with the Microsoft keys, emulated NVMe/AHCI/SD/USB). Real USB bridges, laptop card readers,
  Intel VMD, Thunderbolt, SED drives and real NVMe/SATA SSD behaviour are untested.
- **NVMe sanitize and ATA security erase are untested.** QEMU's NVMe has no sanitize support (`sanicap 0`), so only `nvme format --ses=1` and the `blkdiscard` path were exercised;
  `hdparm --security-erase` cannot be tested in QEMU at all.
- **BitLocker is untested** with a real image (only the `cryptsetup bitlk` support and the clean rejection of a non-BitLocker device).
- **A lost MBR partition table is not restored by any tool tested non-interactively** (4d): `gpart -W` finds nothing on a modern 1 MiB-aligned MBR disk and `testdisk /cmd` lists but does not write
  the partition; use `testdisk /dev/sdX` interactively. Both recovery tests of this kind (MBR, and GPT with both copies wiped) are expected FAILs in the test suite. A GPT with only the
  primary table lost is restored by `gdisk` from the backup copy (tested).
- `extundelete`/`ext4magic` cannot reliably undelete files on a default (metadata_csum) ext4; `ntfsundelete` pads recovered files with zeros to the cluster size.
- On power-off systemd prints `Failed unmounting run-live-medium.mount`; harmless, nothing is written.
- live-config is not installed: `username=`, `hostname=`, `locales=`, `keyboard-layouts=`, `timezone=` and `persistence` kernel parameters do nothing.
- Full list: `iso/docs/KNOWN-ISSUES.md`.

## Built from

Commit `c521eac` (`c521eacf9f8e1be66dbb537bdc5f256a83eb727b`, on top of `c9df148`, the state of the repository before the restructuring). The ISO was built from a clean checkout of that
commit and tested from the same tree; the commits after it only change documentation. Test results, logs and the comparison with the previous ISO (`8c293a6b...`): `iso/docs/TESTING.md`.
Test summary of this image: every check PASS except the four known 4d MBR/GPT tool limitations; all negative controls reported FAIL for the inverted check.
