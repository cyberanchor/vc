# vc — vcnvme-live ISO and VeraCrypt manual

This repository holds two things:

- **vcnvme-live** (this README, repository root): the sources of a live ISO for disk work, described below.
- **[manual/](manual/)**: a corrected VeraCrypt 1.26.31 on Linux manual, in Russian and English, where every
  command was checked in a VM. See [VeraCrypt manual](#veracrypt-manual).

## vcnvme-live

A minimal Debian 13 (trixie) live ISO for **disk recovery, disk audit, secure erase and VeraCrypt**.
It boots to a root console, has **no network at all**, and does not touch any attached disk unless
you run a command that does.

- Console only (no desktop), root autologin on tty1-tty4 and the serial console, no password, no SSH.
- Do-no-harm: no automount, no udisks, no swap activation, no RAID/LVM/dm-crypt auto-assembly, no fsck,
  no fstrim, no smartd; the live medium is found by label only, so no other disk is ever mounted at boot
  (a read-only ext4 mount would replay a dirty journal, which is a write). See [docs/SAFETY.md](docs/SAFETY.md).
- Boot menu: default, load to RAM (`toram`), and **forensic** (every disk read-only at the block level).
- BIOS and UEFI (also with Secure Boot, Debian's signed shim + GRUB).
- Our helpers: `vcnvme` (NVMe secure erase + VeraCrypt), `diskaudit` (strictly read-only health report),
  `sdinfo` (SD/eMMC CID/CSD decoder, fake-card hint), `disk-rw`, `rescue-help`.

## Tools

Full list with one example each: `rescue-help` on the ISO, or [docs/TOOLS.md](docs/TOOLS.md).

| Category | Tools |
|---|---|
| Imaging / rescue | gddrescue, dc3dd, dcfldd, safecopy, myrescue, pv, partclone, fsarchiver, ewf-tools |
| File / partition recovery | testdisk (photorec, fidentify), foremost, scalpel, ext4magic, extundelete, gpart, sleuthkit, ntfsundelete |
| Audit / diagnostics | smartmontools, nvme-cli, hdparm, sdparm, sg3-utils, lsscsi, mmc-utils, f3, ioping, disktype, dmidecode, pciutils, usbutils, xxd, hexedit, util-linux, e2fsprogs |
| Erase | vcnvme, nwipe, hdparm security erase, blkdiscard, sg_format / sg_sanitize |
| Filesystems and containers | ntfs-3g + kernel ntfs3, exfatprogs, dosfstools, mtools, btrfs-progs, xfsprogs, f2fs-tools, jfsutils, hfsprogs, hfsplus, udftools, apfsprogs, libfsapfs-utils, lvm2, mdadm, cryptsetup (LUKS1/2, BitLocker, TrueCrypt/VeraCrypt), kpartx, parted, gdisk, fdisk, chntpw, VeraCrypt 1.26.31 (official console build) |
| Shell | mc, ncdu, rsync, tmux, less, nano, vim-tiny, bash-completion, zstd, xz-utils |

Tools of the original wish list that are **not** on the ISO, with the reason: see [docs/TOOLS.md](docs/TOOLS.md)
(fio, magicrescue, recoverjpeg, dislocker: dependency weight; apfs-fuse: not in Debian).

## Boot menu

1. **VCNVME Live (default)**
2. **VCNVME Live - load to RAM (toram)**: the medium can be removed afterwards
3. **VCNVME Live - forensic: all disks read-only**: kernel parameter `vcforensic`, `disk-rw /dev/X` lifts it for one disk

The menu waits 3 seconds. Every entry names the medium (`live-media=/dev/disk/by-label/VCNVME_LIVE`) and a small initramfs patch stops live-boot from scanning other disks.

## Quick start

1. Write the ISO to a USB stick: `dd if=vcnvme-live-1.0.0-amd64.iso of=/dev/sdX bs=4M conv=fsync status=progress`
   (check the device twice) or attach it as a CD/virtual medium.
2. Boot it. You get a root shell on tty1 (about 13-19 s in QEMU/KVM). `rescue-help` lists the tools.
3. Typical jobs:
   - Health report: `diskaudit /dev/sda -o /tmp`
   - Rescue a failing disk: `ddrescue -d -r3 /dev/sdb /mnt/big/img.raw /mnt/big/map.txt`
   - Recover files from the image: `photorec /d /mnt/big/out/ /cmd /mnt/big/img.raw search`
   - Erase an NVMe and create a VeraCrypt volume: `vcnvme` (wizard) or `vcnvme erase nvme0n1`
4. Mount suspect filesystems read-only: `mount -o ro,noload /dev/sdb1 /mnt` (`noload` = no ext4 journal replay).

## Build

One command on any Linux host with podman or docker (no root needed for rootless podman with `--privileged`
containers; nothing is installed on the host):

    ./build.sh            # writes out/vcnvme-live-1.0.0-amd64.iso, .sha256, .packages, .build.log

It builds a live-build container, downloads the official VeraCrypt 1.26.31 console `.deb` and verifies its
GPG signature (key `5069A233D55A0EEB174A5FC3821ACD02680D16DE`) and sha256, then runs `lb build`.
Details: [docs/BUILDING.md](docs/BUILDING.md). The VeraCrypt `.deb` is never committed.

## Test

`tests/run-tests.sh ISO` runs the whole QEMU/KVM suite (pexpect over the serial console) in a container:
real boot paths (SeaBIOS CD and USB, OVMF, Secure Boot), every tool, a do-no-harm hash test (disks with dirty
ext4 journal, dirty NTFS, swap, LVM, md RAID1, LUKS2, VeraCrypt, NVMe, SD must be bit-identical after boot),
recovery scenarios and a vcnvme regression. Results and logs: [docs/TESTING.md](docs/TESTING.md).
Size of the 1.0.0 ISO: 173 MiB (the previous all-in-one ISO was 423 MiB): squashfs 122.5 MiB, initrd 24.7 MiB, kernel 11.6 MiB.

## Verify the ISO

    sha256sum -c vcnvme-live-1.0.0-amd64.iso.sha256

`.packages` lists every package and version on the ISO. The build is not bit-reproducible.

## Safety notes

Erase commands destroy data irreversibly: `vcnvme` asks you to type the disk serial number. Read
[docs/SAFETY.md](docs/SAFETY.md) (what the ISO does and does not do to your disks, the forensic mode and its limits)
and [docs/nvme-secure-format.md](docs/nvme-secure-format.md) (NVMe sanitize/format and VeraCrypt background).
Known limitations: [docs/KNOWN-ISSUES.md](docs/KNOWN-ISSUES.md).

## VeraCrypt manual

[manual/](manual/) holds a VeraCrypt 1.26.31 on Linux manual: building the console version, normal and hidden
volumes, mounting, password and keyfile changes, header backups, TRIM, SATA and NVMe secure erase.

- [veracrypt-manual.en.html](manual/veracrypt-manual.en.html) (English) and
  [veracrypt-manual.ru.html](manual/veracrypt-manual.ru.html) (Russian).
- [manual/CHANGES.md](manual/CHANGES.md) lists every correction against the original text; each one is a
  separate commit in this repository's history.
- The commands were run against the official VeraCrypt 1.26.31 console build in QEMU; harness and raw logs are
  in [manual/tests/](manual/tests/). What could not be tested in a VM is listed in [manual/README.md](manual/README.md).

## Donate

Support this project with Monero (XMR):

```
4BEb8AUfSwQbGaHSVnBn2sMkFsYvrA6Eq4UyEf3JtcEZJd9eSm96YiZZwMWunKq6fUZSuAomwY4P835ybppBxi3NRY2ncMY
```

## License

MIT, see [LICENSE](LICENSE), except the manual text in [manual/](manual/), which is CC BY 4.0
([manual/LICENSE](manual/LICENSE)); the scripts under manual/tests/ are MIT. The ISO contains software under many other licences (Debian packages: see
`/usr/share/doc/*/copyright` on the image; VeraCrypt: Apache-2.0 / TrueCrypt License 3.0).
