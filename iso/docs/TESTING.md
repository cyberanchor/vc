# Testing

All tests boot the real ISO in QEMU/KVM and drive the root shell over the serial console with `pexpect`
(`iso/tests/lib/vmtest.py`). Nothing is mocked: the kernel, initramfs, systemd, udev rules and tools are the ones on the ISO.

    iso/tests/run-tests.sh iso/out/vcnvme-live-1.0.0-amd64.iso    # whole suite, raw logs in iso/out/test-logs/ (needs /dev/kvm, podman or docker)
    iso/tests/lint.sh                                             # shellcheck -S style + syntax check of every script (container); --local = this host

The test container (`iso/tests/container/Containerfile`: Debian trixie, qemu-system-x86, OVMF, seabios, pexpect, Pillow) is the only
thing installed; the suite takes about an hour on 8 cores.

## What each group does

| Group | Files | Content |
|---|---|---|
| 01 boot paths | `t_boot.py`, `t_menu.py` | SeaBIOS from the ISO as CD and as USB stick, OVMF UEFI, OVMF **Secure Boot with Microsoft keys** (real Debian shim + signed GRUB; only `console=ttyS0` is appended to the kernel lines of copies of `grub.cfg`/`live.cfg`). Checks: root autologin, uid 0, no `user` account, no sudo/python/ssh/curl/gpg/ip, only `lo` in `/sys/class/net`, no NetworkManager/networkd/ssh units, no listening sockets, C.UTF-8, UTC, US keyboard, console font service and a screenshot of Cyrillic text, motd size, `rescue-help`, getty units. Menu: exactly three entries in the configs and on the screen (screenshots in `screenshots/`), and entries 2 (toram) and 3 (forensic) are **selected with the keyboard** in the real bootloaders (BIOS isolinux and UEFI GRUB). |
| 02 tools | `t_tools.py` | `command -v` and a smoke run (version/help) for 97 tools with the expected exit codes; absence of unwanted tools; presence of the storage/input/filesystem kernel modules. |
| 03 do-no-harm | `mkdisks.py`, `t_noharm.py` | Eleven virtual disks: ext4 with a **dirty journal** (VM hard-killed while mounted), NTFS with the **dirty flag**, FAT32, a GPT swap partition, an LVM PV with an LV, a 2-disk md RAID1, LUKS2, a VeraCrypt volume, an NVMe and an SD card (sdhci-pci + sd-card). sha256 of every image before; boot with the **exact kernel command line of the menu entry**; wait 125 s; `lsblk`, `blkid`, `diskaudit` on every disk; check `swapon`, md, dm, LVs, mounts and kernel filesystem messages; power off; sha256 after: all images must be identical. Forensic entry: every block device read-only, writes fail, `disk-rw` lifts exactly one disk, `vcnvme` refuses a read-only disk, and only the `disk-rw` disk may differ afterwards. |
| 04 recovery | `t_recover.py`, `guest/recover_*.sh` | a SD card + `sdinfo` + photorec; b NTFS + ntfsundelete; c ext undelete tools; d lost partition tables; e ddrescue with a dm error target; f filesystems, LUKS2, VeraCrypt (two ways), LVM, mdadm, BitLocker; g f3; h nwipe; i smartctl/hdparm/nvme/diskaudit. |
| 05 vcnvme | `t_vcnvme.py` | Port of the original regression (t1/t2/t3) to the English tool, plus read-only refusals. |
| 06 negative controls | `run-tests.sh` | Every group is run once with one check deliberately inverted (`VCTEST_BREAK`) and must report FAIL; the hash test has a poison run (the guest writes one sector to a disk) that must be detected. |

## Honest limits of this test bed

- Everything is virtual. SATA is QEMU's AHCI `ide-hd`, NVMe is QEMU's NVMe (no sanitize: `sanicap 0`; `nvme format --ses=1` works), SD is `sdhci-pci` + `sd-card`.
  Real hardware (USB bridges, SED drives, laptop card readers `rtsx_*`, Intel VMD, Thunderbolt) was **not** tested; the drivers are present in the kernel tree.
- No BitLocker image was available: only `cryptsetup bitlk` support and the clean rejection of a non-BitLocker device are tested.
- The NTFS dirty flag is set by patching `$Volume` (`iso/tests/lib/ntfsdirty.py`), because neither ntfs-3g nor ntfs3 left it set after the VM kill; this is the on-disk state Windows leaves after an unclean shutdown.
- The forensic mode is a software write blocker (see SAFETY.md).

## Run history (what was fixed because of the tests)

The ISO under test is `vcnvme-live-1.0.0-amd64.iso`, sha256 `9dc971b2de4f3f0da26bf3e30c1514a5e53c43403654b9651b3cddeda3453fdb` (181,403,648 bytes), rebuilt on 2026-12-17 on a clean tree of
commit `c521eac` (restructured repository: helper scripts from `tools/`). This is the commit the image content comes from; the test run used the same tree. Everything committed after
`c521eac` is documentation (this file, the changelog, the release notes draft).
It replaces the ISO `8c293a6b37d97cf1039b4c27a9af278fe77bb09db575ba576552ac1119b2c98f` (commit `261d333`). Comparison of the two (logs `07-squashfs-compare-old-vs-new.log`,
`07-squashfs-listing.diff`, `07-squashfs-content.diff`; the first, discarded rebuild: `07-squashfs-compare-first-rebuild-umask027.log`, `07-first-rebuild-failed-fetch-verify.log`): the `.packages` manifest is **identical** (261 packages, same versions); the squashfs has the same 13,664 entries; the regular files whose
content differs are only the five helper scripts of `tools/` (refactored, new versions), `etc/initramfs-tools/hooks/zz-vcnvme` (one added comment line),
`usr/share/vcnvme-live/nvme-secure-format.md` replaced by `veracrypt-manual.md`, `var/lib/dpkg/status` (the description of the two stub packages names `iso/docs/KNOWN-ISSUES.md`), and build noise
(`etc/os-release` BUILD_ID, `etc/nvme/hostid`, `var/cache/apt/pkgcache.bin`, `var/cache/ldconfig/aux-cache`). The kernel is the same file (same size and name); the initrd is regenerated at every build and is 40 bytes smaller. The 16 `/dev` entries of the listing differ only in their time stamps. The only other listing differences are file modes: the rebuilt image has 0755/0644 for everything that comes from `live-build/config` and `/root` is 0700, the previous image had
0775/0664 (see the fix commit "file modes in the image depended on the umask of the checkout"; the second rebuild, from a checkout made with umask 027, had produced 0750/0640, which is how the defect was found).
The very first rebuild attempt had failed because of a regression of the refactoring (`fetch-verify-veracrypt.sh` ended with "work: unbound variable"), fixed in its own commit; both attempts were discarded and the ISO above is the third build.
Earlier history: the ISO before `8c293a6b` (sha256 `c257d903...`, commit `95dc141`) was replaced because its `i2c-hid.ko` could not load (missing `drm` dependency after the GPU strip).
The first boot of the first working build of the project failed with `BOOT FAILED! Unable to find a medium containing a live file system`; tests then found, among others,
sudo and live-config on the image, no console font service, tty5/tty6 gettys, an NVMe `available_spare 0 %` false FAIL in `diskaudit`, and a series of test-script defects.
Every one has its own `fix(...)` commit (`git log --oneline`). Raw logs of the final run are in `out/test-logs/` (not committed).

Final run notes, stated plainly:
- One uninterrupted `iso/tests/run-tests.sh` run produced every `01`-`06` log (console: `00-run-tests.console`); no group was repeated. Result: every check PASS except the four 4d FAILs below.
- `07-initrd-patch.log` and `07-size-report.log` were made with `iso/tests/check-initrd-patch.py` and `iso/tests/size-report.sh` on the same ISO; the `07-lint-*.log` files are `iso/tests/lint.sh` runs
  (`-x -S style`) with shellcheck 0.10.0 (Debian trixie) and 0.9.0 (Ubuntu 24.04, what the GitHub runner installs), both clean on 32 scripts; `07-pyflakes.log` is pyflakes3 on the Python files;
  `07-install-veracrypt-arch.log` runs the old and the new `install-veracrypt-arch.sh --extract-only` (download, GPG check against the pinned key): both unpack the same binary, sha256 `ed01a234...`.
- The four 4d FAILs (MBR/both-GPT-copies recovery with `gpart` and `testdisk /cmd`) are the same documented tool limitations as in the previous run; they are real results, not harness problems.
- Every negative control reported FAIL for exactly the inverted check (`06-negative-*.log`, "negative control OK" lines in `00-run-tests.console`); the poison run detected the deliberate write.
- `02-tools.log` includes `laptop-input-modules-load(i2c-hid,hid-multitouch,usbhid)`: PASS (the modules are really loaded in the guest) and the `--version` smoke runs of the refactored tools.
- `05-vcnvme.log` checks `vcnvme 1.2.0` (`version-1.2.0`).
- No result below was edited by hand; the appendix is produced by `iso/tests/summarize.py` from the logs.

## Results

| Test (spec item) | Result | Log file |
|---|---|---|
| 1. SeaBIOS, ISO as CD: root autologin, uid 0, no `user`, no sudo, no python3, only `lo`, no NetworkManager, motd fits 80x25, getty units, Cyrillic console screenshot | PASS (22/22) | `01-boot-bios-cd.log` |
| 1. SeaBIOS, ISO as USB stick | PASS (22/22) | `01-boot-bios-usb.log` |
| 1. OVMF UEFI | PASS (22/22) | `01-boot-uefi.log` |
| 1. OVMF Secure Boot with MS keys (shim + signed GRUB; SecureBoot variable = 1) | PASS (23/23) | `01-boot-uefi-secureboot.log` |
| 1. Boot menu: exactly 3 entries (configs + screenshots), entry 3 (forensic) and 2 (toram) selected by keyboard, BIOS | PASS (11/11 each) | `01-menu-bios-entry3.log`, `01-menu-bios-entry2.log` |
| 1. Same, UEFI GRUB | PASS (11/11 each) | `01-menu-uefi-entry3.log`, `01-menu-uefi-entry2.log` |
| 2. Every tool: `command -v` + smoke run, 97 tools, absent tools, kernel modules incl. a real `modprobe` of i2c_hid_acpi/hid_multitouch/usbhid | PASS (100/100) | `02-tools.log` |
| 3. Do-no-harm, default entry: 11 disks bit-identical after boot + `lsblk`/`blkid`/`diskaudit`, 125 s wait, no swap/md/LV/dm/mounts/kernel fs messages | PASS (10/10) | `03-noharm-default.log` (disks: `03-prep-disks.log`) |
| 3. Do-no-harm, forensic entry: all block devices read-only, write fails, `disk-rw` lifts one disk only, vcnvme refuses, only that disk changed | PASS (15/15) | `03-noharm-forensic.log` |
| 3. Hash test can fail: deliberate write detected | PASS | `06-negative-noharm-poison.log` |
| 4a. SD card (sdhci-pci + sd-card): `sdinfo` shows CID data, FAT32 files deleted + quick reformat, photorec recovers 5/5 files byte-identical | PASS | `04a-recover.log` |
| 4b. NTFS: files deleted, `ntfsundelete` recovers 5/5 (identical up to zero padding to the cluster size; 0/5 byte-exact, see KNOWN-ISSUES) | PASS | `04b-recover.log` |
| 4c. ext: deleted files, ext4magic / extundelete. Result is documented, not guaranteed: default ext4: ext4magic 1/5, extundelete 0/5; ext4 without metadata_csum/64bit/orphan_file: 1/5 and 5/5; ext3: 1/5 and 5/5 | PASS (ran; recovered 5/5 with extundelete on legacy ext4 and ext3, **0/5 on default ext4**) | `04c-recover.log` |
| 4d. Lost GPT (primary table wiped): gdisk restores from the backup, 3 filesystems mount, 6/6 files identical, geometry identical | PASS | `04d-recover.log` |
| 4d. Lost MBR: `gpart -W` (found nothing, wrote an empty table), `testdisk /cmd partition_i386,analyze,search,write` (does not write) | **FAIL** | `04d-recover.log` |
| 4d. GPT with both copies wiped: `testdisk /cmd partition_gpt,analyze,search,write` (does not write) | **FAIL** | `04d-recover.log` |
| 4e. ddrescue with a dm `error` target in the middle: copy complete, mapfile marks exactly 51200000+131072, good data hashes match | PASS | `04e-recover.log` |
| 4f. mkfs + mount + write/read + fsck: ext4, xfs, btrfs, f2fs, exfat, vfat, ntfs-3g, ntfs3, hfsplus, udf (+ jfs) | PASS (11/11) | `04f-recover.log` |
| 4f. LUKS2 open; VeraCrypt created/mounted with `veracrypt` and opened with `cryptsetup --type tcrypt --veracrypt`; LVM manual activation; mdadm RAID1 manual assembly | PASS | `04f-recover.log` |
| 4f. BitLocker: `cryptsetup bitlk` present and rejects a non-BitLocker device cleanly | PASS for that; **NOT TESTABLE** with a real BitLocker image (none available; dislocker not on the ISO) | `04f-recover.log` |
| 4g. f3write/f3read on a small FAT32 (0 bytes lost); f3probe --destructive reports a genuine disk as real and a fake-capacity dm device as fake | PASS | `04g-recover.log` |
| 4h. `nwipe --autonuke --nogui --method=zero` on a 32 MiB disk reads back all zeros | PASS | `04h-recover.log` |
| 4i. smartctl -a on SATA (AHCI ide-hd) and NVMe, hdparm -I, nvme smart-log, diskaudit output + guard unit test, SATA/NVMe image hashes unchanged; `diskaudit -o` on the audited disk refused, `-o /tmp` works, get-feature 0x05 valid | PASS (12/12) | `04i-recover.log` |
| 4j. vcnvme 1.2.0 regression: refusals (live medium, mounted, partition, wrong serial, unsupported method, read-only disk), erase auto (format), create, mount, status, umount, passwd (prompt order), check, wizard, USB non-NVMe path | PASS (52/52) | `05-vcnvme.log` |
| 5. Size report | done (numbers below) | `07-size-report.log` |
| Initrd contains the live-boot patch, the forensic rule, no md/LVM auto rules | PASS | `07-initrd-patch.log` |
| shellcheck 0.10.0 and 0.9.0 (`-S style`) + `bash -n`/`sh -n` of 32 scripts; pyflakes of the Python files | PASS (all clean) | `07-lint-shellcheck-0.10-debian-trixie.log`, `07-lint-shellcheck-0.9-ubuntu-24.04.log`, `07-pyflakes.log` |
| `.packages` of the rebuilt ISO equals the previous one; squashfs file lists and file contents compared (differences explained above) | PASS (identical manifest); differences justified | `07-squashfs-compare-old-vs-new.log` |
| `install-veracrypt-arch.sh` 1.1.0 unpacks the same VeraCrypt binary as the old script | PASS | `07-install-veracrypt-arch.log` |
| Negative controls: boot, menu, tools, forensic, recovery, vcnvme each fail when one check is inverted | PASS (each reported FAIL for the inverted check; now also `06-negative-diskaudit.log`) | `06-negative-*.log` |

NOT TESTABLE / not tested: real hardware of any kind; BitLocker volumes; NVMe sanitize (QEMU's NVMe has `sanicap 0`; only `nvme format --ses=1` and the `blkdiscard` path were exercised);
SED/ATA security erase (`hdparm --security-erase`); Secure Boot with keys other than the Microsoft ones in OVMF's default variable store.

## Size report (`07-size-report.log`)

| Item | New (1.0.0) | Old ISO |
|---|---|---|
| ISO | 181,403,648 bytes = 173 MiB | 443,547,648 bytes = 423 MiB (the all-in-one ISO before 1.0.0) |
| squashfs | 128,774,144 bytes = 122.8 MiB | - |
| initrd (xz) | 26,172,316 bytes = 24.9 MiB (old: 41.5 MiB) | 41.5 MiB |
| kernel | 12,199,872 bytes = 11.6 MiB | same kernel family |
| kernel modules (tree, xz-compressed files) | 47 MiB (was 104 MiB before stripping) | |
| packages | 261 (`.packages` manifest) | |
| kernel+initrd copy inside the squashfs | none (`config/rootfs/excludes`) | 52 MiB |

20 largest packages by `Installed-Size` (KiB; note: `linux-image` is listed with its original, unstripped module tree):
linux-image 109194, libicu76 37371, veracrypt-console 36387, libperl5.40 29322, perl-modules-5.40 19993, coreutils 18457, libc6 13225, libdate-manip-perl 11335,
udev 10236, libmagic-mgc 10154, systemd 9944, libssl3t64 8132, perl-base 7815, bash 7196, libsystemd-shared 6825, ewf-tools 6809, dpkg 6587, mc-data 6277, btrfs-progs 5171, util-linux 4986.

## Appendix: every check of the final run

| Log file | Result | Failed checks | Checks |
|---|---|---|---|
| 01-boot-bios-cd.log | 22 PASS |  | 22 |
| 01-boot-bios-usb.log | 22 PASS |  | 22 |
| 01-boot-uefi-secureboot.log | 23 PASS |  | 23 |
| 01-boot-uefi.log | 22 PASS |  | 22 |
| 01-menu-bios-entry2.log | 11 PASS |  | 11 |
| 01-menu-bios-entry3.log | 11 PASS |  | 11 |
| 01-menu-uefi-entry2.log | 11 PASS |  | 11 |
| 01-menu-uefi-entry3.log | 11 PASS |  | 11 |
| 02-tools.log | 100 PASS |  | 100 |
| 03-noharm-default.log | 10 PASS |  | 10 |
| 03-noharm-forensic.log | 15 PASS |  | 15 |
| 03-prep-disks.log | evidence log (no PASS/FAIL checks) |  |  |
| 04a-recover.log | 3 PASS |  | 3 |
| 04b-recover.log | 1 PASS |  | 1 |
| 04c-recover.log | 2 PASS |  | 2 |
| 04d-recover.log | 4 PASS, 4 FAIL | d:mbr-gpart-restores-filesystems-and-files; d:mbr-gpart-table-geometry-identical; d:gpt-both-wiped-testdisk-cmd-write-restores-table; d:mbr-wiped-testdisk-cmd-write-restores-table | 8 |
| 04e-recover.log | 3 PASS |  | 3 |
| 04f-recover.log | 18 PASS |  | 18 |
| 04g-recover.log | 3 PASS |  | 3 |
| 04h-recover.log | 1 PASS |  | 1 |
| 04i-recover.log | 12 PASS |  | 12 |
| 05-vcnvme.log | 52 PASS |  | 52 |
| 06-negative-boot.log | 1 PASS, 1 FAIL | root-autologin-uid0 | 2 |
| 06-negative-diskaudit.log | 8 PASS, 1 FAIL | i:diskaudit-refuses-report-on-audited-disk | 9 |
| 06-negative-menu.log | 0 PASS, 1 FAIL | grub.cfg-has-exactly-3-entries | 1 |
| 06-negative-noharm-forensic.log | 10 PASS, 1 FAIL | forensic-write-fails | 11 |
| 06-negative-noharm-poison.log | 10 PASS |  | 10 |
| 06-negative-recover.log | 2 PASS, 1 FAIL | a:photorec-sd-recovers-all | 3 |
| 06-negative-tools.log | 0 PASS, 1 FAIL | tool:ddrescue | 1 |
| 06-negative-vcnvme.log | 5 PASS, 1 FAIL | refuse-live-medium | 6 |
| 07-first-rebuild-failed-fetch-verify.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-initrd-patch.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-install-veracrypt-arch.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-lint-shellcheck-0.10-debian-trixie.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-lint-shellcheck-0.9-ubuntu-24.04.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-pyflakes.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-size-report.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-squashfs-compare-first-rebuild-umask027.log | evidence log (no PASS/FAIL checks) |  |  |
| 07-squashfs-compare-old-vs-new.log | evidence log (no PASS/FAIL checks) |  |  |

### 01-boot-bios-cd.log

| Check | Result |
|---|---|
| boot-mode-matches | PASS |
| root-autologin-uid0 | PASS |
| no-user-account | PASS |
| no-other-login-accounts | PASS |
| only-root-has-shell | PASS |
| no-sudo-binary | PASS |
| no-python3 | PASS |
| no-network-userland | PASS |
| only-lo-interface | PASS |
| no-NetworkManager | PASS |
| no-NM-ssh-wpa-dhcp-units | PASS |
| no-enabled-network-units | PASS |
| no-listening-sockets | PASS |
| locale-C.UTF-8 | PASS |
| timezone-UTC | PASS |
| keyboard-us | PASS |
| console-font-service-active | PASS |
| console-screenshot-taken | PASS |
| motd-fits-80x25 | PASS |
| rescue-help-works | PASS |
| agetty-autologin-root | PASS |
| gettys-tty1-4-and-ttyS0 | PASS |

### 01-boot-bios-usb.log

| Check | Result |
|---|---|
| boot-mode-matches | PASS |
| root-autologin-uid0 | PASS |
| no-user-account | PASS |
| no-other-login-accounts | PASS |
| only-root-has-shell | PASS |
| no-sudo-binary | PASS |
| no-python3 | PASS |
| no-network-userland | PASS |
| only-lo-interface | PASS |
| no-NetworkManager | PASS |
| no-NM-ssh-wpa-dhcp-units | PASS |
| no-enabled-network-units | PASS |
| no-listening-sockets | PASS |
| locale-C.UTF-8 | PASS |
| timezone-UTC | PASS |
| keyboard-us | PASS |
| console-font-service-active | PASS |
| console-screenshot-taken | PASS |
| motd-fits-80x25 | PASS |
| rescue-help-works | PASS |
| agetty-autologin-root | PASS |
| gettys-tty1-4-and-ttyS0 | PASS |

### 01-boot-uefi-secureboot.log

| Check | Result |
|---|---|
| boot-mode-matches | PASS |
| secureboot-enabled | PASS |
| root-autologin-uid0 | PASS |
| no-user-account | PASS |
| no-other-login-accounts | PASS |
| only-root-has-shell | PASS |
| no-sudo-binary | PASS |
| no-python3 | PASS |
| no-network-userland | PASS |
| only-lo-interface | PASS |
| no-NetworkManager | PASS |
| no-NM-ssh-wpa-dhcp-units | PASS |
| no-enabled-network-units | PASS |
| no-listening-sockets | PASS |
| locale-C.UTF-8 | PASS |
| timezone-UTC | PASS |
| keyboard-us | PASS |
| console-font-service-active | PASS |
| console-screenshot-taken | PASS |
| motd-fits-80x25 | PASS |
| rescue-help-works | PASS |
| agetty-autologin-root | PASS |
| gettys-tty1-4-and-ttyS0 | PASS |

### 01-boot-uefi.log

| Check | Result |
|---|---|
| boot-mode-matches | PASS |
| root-autologin-uid0 | PASS |
| no-user-account | PASS |
| no-other-login-accounts | PASS |
| only-root-has-shell | PASS |
| no-sudo-binary | PASS |
| no-python3 | PASS |
| no-network-userland | PASS |
| only-lo-interface | PASS |
| no-NetworkManager | PASS |
| no-NM-ssh-wpa-dhcp-units | PASS |
| no-enabled-network-units | PASS |
| no-listening-sockets | PASS |
| locale-C.UTF-8 | PASS |
| timezone-UTC | PASS |
| keyboard-us | PASS |
| console-font-service-active | PASS |
| console-screenshot-taken | PASS |
| motd-fits-80x25 | PASS |
| rescue-help-works | PASS |
| agetty-autologin-root | PASS |
| gettys-tty1-4-and-ttyS0 | PASS |

### 01-menu-bios-entry2.log

| Check | Result |
|---|---|
| grub.cfg-has-exactly-3-entries | PASS |
| grub-entry-titles | PASS |
| isolinux-live.cfg-has-exactly-3-entries | PASS |
| only-entry-3-is-forensic | PASS |
| only-entry-2-is-toram | PASS |
| all-entries-name-the-live-medium | PASS |
| timeouts-about-3s | PASS |
| quiet-low-loglevel-no-splash | PASS |
| menu-visible-on-screen | PASS |
| keyboard-selection-booted-entry-2-toram | PASS |
| toram-medium-copied-to-ram | PASS |

### 01-menu-bios-entry3.log

| Check | Result |
|---|---|
| grub.cfg-has-exactly-3-entries | PASS |
| grub-entry-titles | PASS |
| isolinux-live.cfg-has-exactly-3-entries | PASS |
| only-entry-3-is-forensic | PASS |
| only-entry-2-is-toram | PASS |
| all-entries-name-the-live-medium | PASS |
| timeouts-about-3s | PASS |
| quiet-low-loglevel-no-splash | PASS |
| menu-visible-on-screen | PASS |
| keyboard-selection-booted-entry-3-forensic | PASS |
| forensic-entry-sets-ro-on-attached-disk | PASS |

### 01-menu-uefi-entry2.log

| Check | Result |
|---|---|
| grub.cfg-has-exactly-3-entries | PASS |
| grub-entry-titles | PASS |
| isolinux-live.cfg-has-exactly-3-entries | PASS |
| only-entry-3-is-forensic | PASS |
| only-entry-2-is-toram | PASS |
| all-entries-name-the-live-medium | PASS |
| timeouts-about-3s | PASS |
| quiet-low-loglevel-no-splash | PASS |
| menu-visible-on-screen | PASS |
| keyboard-selection-booted-entry-2-toram | PASS |
| toram-medium-copied-to-ram | PASS |

### 01-menu-uefi-entry3.log

| Check | Result |
|---|---|
| grub.cfg-has-exactly-3-entries | PASS |
| grub-entry-titles | PASS |
| isolinux-live.cfg-has-exactly-3-entries | PASS |
| only-entry-3-is-forensic | PASS |
| only-entry-2-is-toram | PASS |
| all-entries-name-the-live-medium | PASS |
| timeouts-about-3s | PASS |
| quiet-low-loglevel-no-splash | PASS |
| menu-visible-on-screen | PASS |
| keyboard-selection-booted-entry-3-forensic | PASS |
| forensic-entry-sets-ro-on-attached-disk | PASS |

### 02-tools.log

| Check | Result |
|---|---|
| tool:ddrescue | PASS |
| tool:dc3dd | PASS |
| tool:dcfldd | PASS |
| tool:safecopy | PASS |
| tool:myrescue | PASS |
| tool:pv | PASS |
| tool:partclone.ext4 | PASS |
| tool:fsarchiver | PASS |
| tool:ewfacquire | PASS |
| tool:ewfverify | PASS |
| tool:ewfinfo | PASS |
| tool:testdisk | PASS |
| tool:photorec | PASS |
| tool:fidentify | PASS |
| tool:foremost | PASS |
| tool:scalpel | PASS |
| tool:ext4magic | PASS |
| tool:extundelete | PASS |
| tool:gpart | PASS |
| tool:fls | PASS |
| tool:icat | PASS |
| tool:mmls | PASS |
| tool:ntfsundelete | PASS |
| tool:smartctl | PASS |
| tool:nvme | PASS |
| tool:hdparm | PASS |
| tool:sdparm | PASS |
| tool:sg_inq | PASS |
| tool:sg_format | PASS |
| tool:sg_sanitize | PASS |
| tool:lsscsi | PASS |
| tool:mmc | PASS |
| tool:f3write | PASS |
| tool:f3read | PASS |
| tool:f3probe | PASS |
| tool:ioping | PASS |
| tool:disktype | PASS |
| tool:dmidecode | PASS |
| tool:lspci | PASS |
| tool:lsusb | PASS |
| tool:xxd | PASS |
| tool:hexedit | PASS |
| tool:lsblk | PASS |
| tool:blkid | PASS |
| tool:wipefs | PASS |
| tool:blkdiscard | PASS |
| tool:fstrim | PASS |
| tool:badblocks | PASS |
| tool:debugfs | PASS |
| tool:dumpe2fs | PASS |
| tool:nwipe | PASS |
| tool:ntfsfix | PASS |
| tool:ntfsclone | PASS |
| tool:ntfsinfo | PASS |
| tool:ntfs-3g | PASS |
| tool:mkfs.exfat | PASS |
| tool:fsck.exfat | PASS |
| tool:mkfs.vfat | PASS |
| tool:mformat | PASS |
| tool:mkfs.btrfs | PASS |
| tool:btrfs | PASS |
| tool:mkfs.xfs | PASS |
| tool:xfs_repair | PASS |
| tool:mkfs.f2fs | PASS |
| tool:fsck.f2fs | PASS |
| tool:mkfs.jfs | PASS |
| tool:jfs_fsck | PASS |
| tool:mkfs.hfsplus | PASS |
| tool:fsck.hfsplus | PASS |
| tool:mkudffs | PASS |
| tool:udfinfo | PASS |
| tool:apfsck | PASS |
| tool:fsapfsinfo | PASS |
| tool:lvm | PASS |
| tool:mdadm | PASS |
| tool:cryptsetup | PASS |
| tool:kpartx | PASS |
| tool:parted | PASS |
| tool:gdisk | PASS |
| tool:sgdisk | PASS |
| tool:fdisk | PASS |
| tool:chntpw | PASS |
| tool:veracrypt | PASS |
| tool:mc | PASS |
| tool:ncdu | PASS |
| tool:rsync | PASS |
| tool:tmux | PASS |
| tool:less | PASS |
| tool:nano | PASS |
| tool:vi | PASS |
| tool:zstd | PASS |
| tool:xz | PASS |
| tool:vcnvme | PASS |
| tool:diskaudit | PASS |
| tool:sdinfo | PASS |
| tool:rescue-help | PASS |
| tool:disk-rw | PASS |
| absent:python3,sudo,curl,wget,ssh,gpg,nmcli,ip,nft,wpa | PASS |
| kernel-modules-for-storage-input-fs-present | PASS |
| laptop-input-modules-load(i2c-hid,hid-multitouch,usbhid) | PASS |

### 03-noharm-default.log

| Check | Result |
|---|---|
| cmdline-matches-entry | PASS |
| cmdline-names-the-live-medium | PASS |
| diskaudit-ran-on-all-disks | PASS |
| swapon-empty | PASS |
| no-md-devices | PASS |
| dmsetup-ls-empty | PASS |
| no-active-lv | PASS |
| no-attached-disk-mounted | PASS |
| no-kernel-filesystem-mount-of-attached-disks | PASS |
| all-images-unchanged-after-boot | PASS |

### 03-noharm-forensic.log

| Check | Result |
|---|---|
| cmdline-matches-entry | PASS |
| cmdline-names-the-live-medium | PASS |
| diskaudit-ran-on-all-disks | PASS |
| swapon-empty | PASS |
| no-md-devices | PASS |
| dmsetup-ls-empty | PASS |
| no-active-lv | PASS |
| no-attached-disk-mounted | PASS |
| no-kernel-filesystem-mount-of-attached-disks | PASS |
| forensic-all-block-devices-ro | PASS |
| forensic-write-fails | PASS |
| disk-rw-allows-write-on-one-disk | PASS |
| disk-rw-others-stay-ro | PASS |
| vcnvme-refuses-readonly-disk | PASS |
| only-the-disk-rw-disk-changed | PASS |

### 04a-recover.log

| Check | Result |
|---|---|
| a:sdinfo-decodes-cid | PASS |
| a:sdinfo-csd-capacity | PASS |
| a:photorec-sd-recovers-all | PASS |

### 04b-recover.log

| Check | Result |
|---|---|
| b:ntfsundelete-recovers-all | PASS |

### 04c-recover.log

| Check | Result |
|---|---|
| c:ext4magic-and-extundelete-ran | PASS |
| c:ext-undelete-recovered-something | PASS |

### 04d-recover.log

| Check | Result |
|---|---|
| d:gpt-primary-wiped-gdisk-table-really-gone | PASS |
| d:gpt-primary-wiped-gdisk-restores-filesystems-and-files | PASS |
| d:gpt-primary-wiped-gdisk-table-geometry-identical | PASS |
| d:mbr-gpart-table-really-gone | PASS |
| d:mbr-gpart-restores-filesystems-and-files | FAIL |
| d:mbr-gpart-table-geometry-identical | FAIL |
| d:gpt-both-wiped-testdisk-cmd-write-restores-table | FAIL |
| d:mbr-wiped-testdisk-cmd-write-restores-table | FAIL |

### 04e-recover.log

| Check | Result |
|---|---|
| e:ddrescue-mapfile-marks-exact-bad-range | PASS |
| e:ddrescue-good-data-hashes-match | PASS |
| e:ddrescue-copy-complete-size | PASS |

### 04f-recover.log

| Check | Result |
|---|---|
| f:fs-ext4 | PASS |
| f:fs-xfs | PASS |
| f:fs-btrfs | PASS |
| f:fs-f2fs | PASS |
| f:fs-exfat | PASS |
| f:fs-vfat | PASS |
| f:fs-ntfs-3g | PASS |
| f:fs-ntfs3 | PASS |
| f:fs-hfsplus | PASS |
| f:fs-udf | PASS |
| f:fs-jfs | PASS |
| f:luks2-open-and-read | PASS |
| f:veracrypt-create-mount-read | PASS |
| f:cryptsetup-tcrypt-veracrypt-open | PASS |
| f:lvm-manual-activate-and-read | PASS |
| f:mdadm-raid1-manual-assemble | PASS |
| f:cryptsetup-has-bitlk-support | PASS |
| f:bitlk-rejects-non-bitlocker | PASS |

### 04g-recover.log

| Check | Result |
|---|---|
| g:f3write-f3read-genuine-disk | PASS |
| g:f3probe-genuine-disk-is-real | PASS |
| g:f3probe-detects-fake-capacity | PASS |

### 04h-recover.log

| Check | Result |
|---|---|
| h:nwipe-zero-method-reads-back-all-zeros | PASS |

### 04i-recover.log

| Check | Result |
|---|---|
| i:smartctl-a-sata | PASS |
| i:hdparm-I-sata | PASS |
| i:smartctl-a-nvme | PASS |
| i:nvme-smart-log | PASS |
| i:diskaudit-nvme-summary-and-files | PASS |
| i:diskaudit-sata-summary-and-files | PASS |
| i:diskaudit-guard-refused-nothing | PASS |
| i:diskaudit-guard-blocks-writers-allows-readers | PASS |
| i:diskaudit-refuses-report-on-audited-disk | PASS |
| i:diskaudit-other-output-dir-still-works | PASS |
| i:diskaudit-nvme-get-feature-0x05-no-invalid-field | PASS |
| i:sata-and-nvme-image-hash-unchanged-by-read-only-tools | PASS |

### 05-vcnvme.log

| Check | Result |
|---|---|
| version-1.2.0 | PASS |
| list | PASS |
| info-ns | PASS |
| info-ctrl | PASS |
| ns-count | PASS |
| refuse-live-medium | PASS |
| refuse-mounted | PASS |
| refuse-partition | PASS |
| refuse-partition-create | PASS |
| refuse-readonly-erase | PASS |
| refuse-readonly-create | PASS |
| refuse-readonly-passwd | PASS |
| refuse-readonly-mount-rw | PASS |
| disk-rw-lifts-flag | PASS |
| wrong-serial | PASS |
| wrong-serial-untouched | PASS |
| unsupported-method-refused-before-confirm | PASS |
| bogus-method | PASS |
| marker-intact-after-refusals | PASS |
| erase-auto-format | PASS |
| erase-marker-gone | PASS |
| create | PASS |
| mount | PASS |
| status | PASS |
| refuse-mounted-vc | PASS |
| refuse-create-mounted | PASS |
| passwd-refused-mounted | PASS |
| list-shows-busy | PASS |
| refuse-double-mount | PASS |
| umount-mnt | PASS |
| umounted | PASS |
| wrong-password-refused | PASS |
| mount-ro | PASS |
| mount-ro-is-readonly | PASS |
| umount-disk | PASS |
| check-chi2-random | PASS |
| passwd-interactive-keyfile | PASS |
| passwd-prompt-order | PASS |
| old-pw-refused-after-passwd | PASS |
| keyfile-still-required | PASS |
| new-pw-ok | PASS |
| data-intact-after-passwd | PASS |
| passwd-with-keyfile-option | PASS |
| passwd-no-keyfile-prompt-with-option | PASS |
| pw3-ok | PASS |
| passwd-missing-keyfile | PASS |
| wizard | PASS |
| wizard-umount | PASS |
| wizard-volume-remount | PASS |
| info-usb | PASS |
| usb-format-refused | PASS |
| usb-erase-discard | PASS |

### 06-negative-boot.log

| Check | Result |
|---|---|
| boot-mode-matches | PASS |
| root-autologin-uid0 | FAIL |

### 06-negative-diskaudit.log

| Check | Result |
|---|---|
| i:smartctl-a-sata | PASS |
| i:hdparm-I-sata | PASS |
| i:smartctl-a-nvme | PASS |
| i:nvme-smart-log | PASS |
| i:diskaudit-nvme-summary-and-files | PASS |
| i:diskaudit-sata-summary-and-files | PASS |
| i:diskaudit-guard-refused-nothing | PASS |
| i:diskaudit-guard-blocks-writers-allows-readers | PASS |
| i:diskaudit-refuses-report-on-audited-disk | FAIL |

### 06-negative-menu.log

| Check | Result |
|---|---|
| grub.cfg-has-exactly-3-entries | FAIL |

### 06-negative-noharm-forensic.log

| Check | Result |
|---|---|
| cmdline-matches-entry | PASS |
| cmdline-names-the-live-medium | PASS |
| diskaudit-ran-on-all-disks | PASS |
| swapon-empty | PASS |
| no-md-devices | PASS |
| dmsetup-ls-empty | PASS |
| no-active-lv | PASS |
| no-attached-disk-mounted | PASS |
| no-kernel-filesystem-mount-of-attached-disks | PASS |
| forensic-all-block-devices-ro | PASS |
| forensic-write-fails | FAIL |

### 06-negative-noharm-poison.log

| Check | Result |
|---|---|
| cmdline-matches-entry | PASS |
| cmdline-names-the-live-medium | PASS |
| diskaudit-ran-on-all-disks | PASS |
| swapon-empty | PASS |
| no-md-devices | PASS |
| dmsetup-ls-empty | PASS |
| no-active-lv | PASS |
| no-attached-disk-mounted | PASS |
| no-kernel-filesystem-mount-of-attached-disks | PASS |
| hash-test-detects-deliberate-write | PASS |

### 06-negative-recover.log

| Check | Result |
|---|---|
| a:sdinfo-decodes-cid | PASS |
| a:sdinfo-csd-capacity | PASS |
| a:photorec-sd-recovers-all | FAIL |

### 06-negative-tools.log

| Check | Result |
|---|---|
| tool:ddrescue | FAIL |

### 06-negative-vcnvme.log

| Check | Result |
|---|---|
| version-1.2.0 | PASS |
| list | PASS |
| info-ns | PASS |
| info-ctrl | PASS |
| ns-count | PASS |
| refuse-live-medium | FAIL |

