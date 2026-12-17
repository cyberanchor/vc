# Safety: what the ISO does (and does not do) to attached disks

A recovery disk must not change the evidence. This is how vcnvme-live tries to guarantee that, and where the limits are.
Every statement below that says "tested" is backed by a log listed in [TESTING.md](TESTING.md).

## 1. Default boot: nothing is written unless you run a command

| Risk | Measure |
|---|---|
| live-boot mounts candidate devices to find its medium (a read-only ext4 mount **replays a dirty journal**, i.e. writes) | Kernel parameter `live-media=/dev/disk/by-label/VCNVME_LIVE`, **plus a patch**: stock live-boot falls back to scanning and mounting every block device when the named medium is not found yet, and `live-media-timeout` cannot prevent that (it also disables the check of the named device; see [patches/README.md](../patches/README.md)). Our initramfs hook removes the fall-back, so live-boot retries only the labelled medium. Proven by the hash test (dirty ext4 + dirty NTFS stay bit-identical, no kernel filesystem-mount messages for attached disks). |
| automount | no udisks2, no desktop, empty `/etc/fstab`, `systemd.gpt_auto=0` (no GPT auto mount/swap) |
| swap | no swap activation; found swap partitions stay untouched (tested: `swapon --show` is empty) |
| md RAID | `/etc/mdadm/mdadm.conf` is `AUTO -all`; the udev rule `64-md-raid-assembly.rules` is masked (also inside the initramfs); mdadm timers/services masked |
| LVM | `69-dm-lvm.rules` masked (also in the initramfs), `auto_activation_volume_list = []`, `event_activation = 0`, all lvm2 activation/monitor units masked |
| dm-crypt | empty `/etc/crypttab`, no cryptsetup-initramfs |
| fsck / trim / SMART daemon | `systemd-fsck` has nothing to check (no fstab); `fstrim.timer`, `e2scrub*`, `smartd`, `man-db`, `apt-daily*` masked |
| network / remote | there is no network stack, no SSH, no browser; the kernel has no network drivers (module tree removed) |

Reading is not free either: `blkid`, `lsblk`, `smartctl -x`, `nvme smart-log` and friends only read. `diskaudit`
enforces that with an allow-list (it refuses `nvme format|sanitize|set-feature|...`, `smartctl -t|-s|-X|...`).

## 2. Forensic boot entry (`vcforensic`)

A udev rule (`/etc/udev/rules.d/00-vcnvme-forensic.rules`, also copied into the initramfs) runs
`blockdev --setro` on every block device of type disk/partition the moment it appears, except loop, ram and zram.
Consequences:

- Any write to a disk or partition fails with `Operation not permitted`/`Read-only` at the **block layer**
  (this includes the live medium; it is read-only media anyway and the rule cannot trust a label).
  This is a software write blocker and not a hardware one: a bug in the kernel or a firmware quirk (for
  example a USB bridge that does something on its own) is not covered. For court-grade evidence use a hardware write blocker.
- `disk-rw /dev/X` lifts the flag for exactly one disk and its partitions; `disk-rw --ro /dev/X` restores it;
  `disk-rw` alone shows the state. A later `add` event (re-reading the partition table, replugging) sets it again.
- `vcnvme erase|create|passwd` and a read-write `vcnvme mount` refuse a read-only disk with a message pointing to `disk-rw`.
- Mount filesystems with `-o ro` (ext4: `ro,noload`). On a read-only device the kernel refuses to replay a journal anyway;
  `mount -o ro` without `noload` then fails with a clear error instead of writing.
- LVM/md/dm-crypt on read-only disks: use `vgchange -ay --readonly`, `mdadm --assemble --readonly`, `cryptsetup open --readonly`.

## 3. What is always your responsibility

- Erase commands (`vcnvme erase`, `nwipe`, `blkdiscard`, `hdparm --security-erase`, `sg_format`, `f3probe --destructive`,
  `mkfs.*`, `wipefs`) destroy data. `vcnvme` requires typing the serial number; the others do not ask.
- `ntfsfix`, `e2fsck`, `xfs_repair`, `btrfs check --repair`, `fsck.*` without `-n` change the filesystem. Image the disk first.
- `testdisk` writes the partition table when you tell it to. Work on an image or a copy where possible.
- Hardware matters: failing disks should be imaged with `ddrescue` before any repair attempt.

## 4. What is removed from the image (and what that costs)

No network or wireless/ethernet/Bluetooth kernel modules, no firmware (Wi-Fi/GPU/NIC firmware: nothing on the ISO needs it;
storage controllers that need firmware blobs, e.g. some Fibre Channel HBAs, will not work), no GPU drivers (only the DRM core drm.ko stays: i2c-hid needs it), no sound/media drivers
(the console runs on the built-in EFI/VGA framebuffer), no Python/gnupg/curl/wget/sudo, no `user` account, no locales other
than `C.UTF-8`, no man pages and no `/usr/share/doc` except the `copyright` files, no udev hwdb (vendor names for
`lsusb`-style lookups come from `usb.ids`/`pci.ids`), VeraCrypt translations other than English.
