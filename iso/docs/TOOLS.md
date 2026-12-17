# Tools on the ISO

`rescue-help [category]` prints this with one example per tool. Debian package in parentheses.

## Imaging / rescue
`ddrescue` (gddrescue), `dc3dd`, `dcfldd`, `safecopy`, `myrescue`, `pv`, `partclone.*` (partclone), `fsarchiver`,
`ewfacquire`/`ewfverify`/`ewfmount` (ewf-tools)

## File and partition recovery
`testdisk`, `photorec`, `fidentify` (testdisk), `foremost`, `scalpel`, `ext4magic`, `extundelete`, `gpart`,
`fls`/`icat`/`mmls`/`tsk_recover` (sleuthkit), `ntfsundelete` (ntfs-3g)

## Audit and diagnostics
`smartctl` (smartmontools; smartd masked), `nvme` (nvme-cli), `hdparm`, `sdparm`, `sg_*` (sg3-utils), `lsscsi`, `mmc` (mmc-utils),
`f3write`/`f3read`/`f3probe` (f3), `ioping`, `disktype`, `dmidecode`, `lspci`, `lsusb`, `xxd`, `hexedit`,
`lsblk`/`blkid`/`wipefs`/`blkdiscard`/`fstrim` (util-linux), `badblocks`/`debugfs`/`dumpe2fs` (e2fsprogs), `diskaudit`, `sdinfo`

## Erase
`vcnvme` (NVMe sanitize/format/discard with serial confirmation), `nwipe`, `hdparm --security-erase`, `blkdiscard`,
`sg_format`, `sg_sanitize`

## Filesystems and containers
ntfs-3g (`ntfsfix`, `ntfsundelete`, `ntfsclone`, `ntfsinfo`) and kernel `ntfs3`; exfatprogs; dosfstools; mtools; btrfs-progs; xfsprogs;
f2fs-tools; jfsutils; hfsprogs + hfsplus (HFS+ fsck/mkfs/mount); udftools; apfsprogs (`apfsck`) and libfsapfs-utils
(`fsapfsinfo`, read-only APFS); lvm2; mdadm; cryptsetup (LUKS1/2, `--type bitlk`, `--type tcrypt --veracrypt`); kpartx; parted;
gdisk/sgdisk; fdisk; chntpw (offline Windows registry/password); `veracrypt` (official 1.26.31 console build).

## Shell utilities
mc, ncdu, rsync, tmux, less, nano, vim-tiny (`vi`), bash-completion, zstd, xz-utils

## Requested but NOT on the ISO

| Tool | Why |
|---|---|
| fio | Debian's build links Ceph/Gluster/RDMA libraries and pulls python3: about 73 MiB installed on top of the base. `ioping`, `dd`, `f3` and `ddrescue` cover the use cases here. |
| recoverjpeg | pulls graphicsmagick and its image libraries plus python3: about 60 MiB installed. `photorec`, `foremost` and `scalpel` carve JPEGs. |
| magicrescue | pulls dcraw, flac, mpg123, sqlite and audio libraries: about 25 MiB installed. Same carving tools cover it. |
| dislocker | pulls the Ruby interpreter and libraries: about 34 MiB installed. `cryptsetup open --type bitlk` opens BitLocker volumes. |
| apfs-fuse | not packaged in Debian trixie (`apfsprogs` and `libfsapfs-utils` are). |

Everything else on the wish list is in Debian trixie (main/contrib) and on the ISO. Sizes are `Installed-Size` deltas measured with
`apt-get -s install --no-install-recommends` on top of a small base set; see docs/TESTING.md for the size report of the final image.
