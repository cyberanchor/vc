# Known issues and limitations

(Entries are added as defects are found and cannot be fixed; see TESTING.md for test-specific limitations.)

- The forensic mode is a software write blocker (see SAFETY.md section 2).
- The manual on the image (`/usr/share/vcnvme-live/veracrypt-manual.md`) is the repository README.md: its relative links (`tools/`, `iso/`, `manual-verification/`) and the table of
  contents anchors work on GitHub, not on the image (there is no browser and no network; read it with `less`).
- Secure erase of NVMe inside QEMU: the emulated NVMe has no sanitize support (sanicap 0); only `nvme format --ses=1` was tested.
  Real hardware sanitize paths are unverified on this ISO.
- BitLocker: `cryptsetup` support is present but could not be tested with a real BitLocker image (none available); `dislocker` is not on the ISO.
- **python3 stub**: xfsprogs hard-depends on `python3` and `python3-dbus` (only for `xfs_scrub_all`, which is deleted).
  To keep Python off the image the build purges all Python packages with `dpkg --purge --force-depends` and installs an
  empty package named `python3` (version `0.0.0~vcnvme-stub`, `Multi-Arch: allowed` because xfsprogs depends on `python3:any`) that `Provides: python3-dbus`, so dpkg/apt stay consistent.
  Cost avoided: python3.13 + libpython + python3-dbus (about 30 MiB installed). Side effect: the `.packages` manifest lists `python3 0.0.0~vcnvme-stub`, and
  `xfs_scrub` (online scrub, needs libicu, useless for recovery) is removed.
- **sudo stub**: the official `veracrypt-console` .deb has `Depends: sudo` (VeraCrypt calls sudo when started by a normal user).
  There is no sudo on the image; the build purges it and installs an empty package named `sudo` (`0.0.0~vcnvme-stub`) so that dpkg stays consistent.
- **live-config is not installed** (live-build adds it unless the package list `live.list.chroot` exists). Consequence: the kernel parameters of
  live-config (`username=`, `hostname=`, `locales=`, `keyboard-layouts=`, `timezone=`, `persistence`) do nothing. Language, keyboard and timezone are fixed in the image.
- On poweroff, systemd prints `Failed unmounting run-live-medium.mount` (the squashfs loop device still holds the medium); harmless, nothing is written.
- **Lost MBR partition table is not restored by any tool tested non-interactively.** `gpart -W` (0.3) found no partition on a modern
  1 MiB-aligned MBR disk and wrote an empty table (test `04d`: `mbr-gpart-restores-filesystems-and-files` FAIL). `testdisk` 7.2 in `/cmd` mode lists
  the partitions in its quick search, but its `write` command reports `No partition found or selected for recovery`; the partition has to be
  accepted in the interactive screen (`testdisk /dev/sdX`, Analyse, Quick Search, Write), which the serial test harness does not drive
  (one scripted attempt with piped keys found two of three partitions and did not finish). GPT is different: when only the primary table is lost,
  `gdisk` restores it from the backup copy (answer `1` = Use current GPT, then `w`; tested, all three filesystems and six files identical).
- **extundelete/ext4magic on default ext4**: with the default `mkfs.ext4` features (metadata_csum, 64bit, orphan_file) `extundelete` recovered 0 of 5 deleted files,
  `ext4magic` 1 of 5; with `^metadata_csum,^64bit,^orphan_file` or on ext3 `extundelete` recovered 5 of 5 (test `04c`). Modern ext4 cannot be undeleted reliably; use `photorec`/`foremost`/`scalpel` on an image.
- **ntfsundelete** writes recovered files padded with zeros to the cluster size, so the whole-file sha256 differs (the original-size prefix is identical; test `04b`).
- **Image size**: the largest avoidable parts are the Perl stack (`perl`, `libperl5.40`, `perl-modules-5.40`, `libdate-manip-perl`: about 60 MiB installed,
  pulled in only by sleuthkit's `mactime.pl`) and ICU (`libicu76`, 37 MiB installed, needed by libxml2 and xfsprogs). Stubbing the Perl packages would save roughly 15 MiB
  of squashfs at the cost of `mactime`; not done in 1.0.0.
- The initrd is 24.7 MiB (xz, `MODULES=most` so that any storage controller works); a `MODULES=dep` initrd would not boot on other hardware.
- `Failed unmounting run-live-medium.mount` is printed on poweroff (see above).
- The UEFI boot test needed GRUB's menu to be recognised on screen; a human selecting an entry within the 3 s timeout works the same way.
