# VeraCrypt on Linux: corrected manual (1.26.31)

A step-by-step manual for building the VeraCrypt console binary, creating a whole-disk
AES + Argon2id volume on a raw device, hidden volumes, mounting, password change, header
backup, and preparing SATA and NVMe SSDs. It is a corrected edition of an earlier manual
written for VeraCrypt 1.26.29 on an ADATA SU650 SATA SSD. Every command that could be
tested was run for real in a virtual machine; everything that could not be tested is
marked in the text and listed below.

- `veracrypt-manual.ru.html` - the manual in Russian (the original language).
- `veracrypt-manual.en.html` - a faithful English translation (same structure, same commands).
- `CHANGES.md` - every correction: section, old text, new text, why, how it was verified.
- `tests/` - the scripts used to verify the commands and `tests/logs/` with the raw logs
  (`tests/CHANGES.tmpl.md` + `tests/make_changes.py` regenerate `CHANGES.md` with log line numbers).
- `LICENSE` - CC BY 4.0 for the text; the scripts in `tests/` are MIT (see below).

VeraCrypt version covered: **1.26.31** (released 2 November 2026; signing key
`5069A233D55A0EEB174A5FC3821ACD02680D16DE`).

## What was corrected (summary, details in CHANGES.md)

1. Password change (section 9): the original `printf '%s\n%s' "$OLD" "$NEW" | veracrypt --stdin -C ...`
   silently sets an EMPTY password (`--stdin` reads only the first line). Replaced with the
   interactive `veracrypt -t -C`, with the real prompt order, verified.
2. Section 11 step 4 used `$PASS` after `unset PASS` (empty password). Fixed.
3. Section 7 (TRIM): the claim that discards reach the SSD was wrong on Linux. VeraCrypt creates
   the dm-crypt table without `allow_discards`; the speed-trade-off paragraph and the
   `-m nokernelcrypto` advice were removed. The official "Trim Operation" page says something
   different; the discrepancy is documented.
4. Section 5.4 (hidden volume): a `#` comment before the `\` line continuation broke the command. Fixed.
5. Section 1.4: `make NOGUI=1` does not build without wxWidgets; the official console build is
   `make WXSTATIC=1 NOGUI=1 WX_ROOT=... wxbuild` followed by `make WXSTATIC=1 NOGUI=1`.
6. Version 1.26.29 -> 1.26.31 everywhere, release facts taken from the official release notes only.
7. The `hdparm` sections are marked SATA-only; a new section 3a covers NVMe
   (`nvme sanitize` / `nvme format --ses`), including USB-NVMe adapters.
8. `-d` (dismount) is deprecated in 1.26.x; the manual uses and explains `-u` / `--unmount`.

New errors found while testing (not in the list you were given), all fixed:

- Section 5.4: the original advice to create ext4 on the outer volume under hidden-volume
  protection fails (`mkfs.ext4` reaches the hidden area; I/O error). FAT32 works. New section 5.5.
- Section 6.2/6.3/11: the mount point must already exist in 1.26.31, otherwise the mount fails.
- Section 3.4: hdparm treats the password `NULL` as an empty password; recovery from a half-done erase added.
- Section 10: the CVE-2026-54073 note had the wrong version range (1.26.6-1.26.28, not 1.26.24)
  and omitted that it concerns hidden volumes in file containers.
- Section 8: the `fdisk -l` comment did not match what current fdisk prints.
- Section 9: `-C --hash=X` selects the KDF used to OPEN the volume; the new KDF is `--new-hash`.
  Header backup needs `--random-source` or 320 typed characters.
- Section 1.2: the AppImage is a GUI build that needs GTK 3 even for `-t`.
- Section 5.3: VeraCrypt refuses to create a volume on a device that still has partitions.
- New verified section 6.4 (filesystem at creation time, `-m ro`, `--fs-options`) and an expanded 9.2 (header backup/restore).

## How the commands were verified

- A Debian 13 live image containing the official VeraCrypt 1.26.31 console binary, `hdparm`
  and `nvme-cli`, was booted in QEMU/KVM (direct kernel boot, serial console)
  inside a podman container on a build host. Test disks: three AHCI/SATA disks (2 GiB, 1 GiB, 1 GiB),
  one emulated NVMe disk (1 GiB), raw sparse files.
- `tests/vmtests.py` drives the guest shell with pexpect: it runs the manual's commands (device names
  looked up by serial number, passwords typed at the `read -rsp` prompts, interactive VeraCrypt prompts
  answered and logged). It records PASS/FAIL checks; the result is in `tests/logs/vm-run.log`
  and `tests/logs/vm-run.log.summary`. `tests/vmd.py` is the small exploration daemon used earlier.
- Section 1.2/1.3: the official AppImage and `setup.tar.bz2` were downloaded, GPG signatures and
  SHA-256 sums verified, the tarball recipe of 1.3 was executed up to `ldd` (`tests/logs/gpg-verify.log`,
  `section-1.2-appimage.log`, `section-1.3-tarball.log`).
- Section 1.4: the 1.26.31 source tarball was built in a Debian 13 container with a static wxWidgets 3.2.6,
  both the failing `make NOGUI=1` and the working official recipe (`tests/logs/build-1.4.log`).
- Facts about releases and TRIM come from the official release notes and documentation pages
  (excerpts in `tests/logs/official-docs-excerpts.txt`).
- The two manuals contain identical commands (`tests/compare_commands.py`: every `<pre>` block equal after removing comments and translated strings).
- Both HTML files were validated (well-formed, no duplicate ids, no broken internal anchors) with
  `tests/validate.py` (html5lib strict parser + tidy) inside the container: `tests/logs/validate.log`.

## What could NOT be tested

- ATA Secure Erase (`hdparm --security-*`) on a real SATA SSD: QEMU does not implement the ATA
  Security feature set. The commands in sections 2 and 3.4 are documented from hdparm behaviour only
  (`hdparm` printing `security_password: ""` for `NULL` was observed).
- `nvme sanitize` and `nvme sanitize-log`: the emulated NVMe controller does not support sanitize
  (`sanicap = 0`). `nvme format --ses=1` was tested; `--ses=2` is accepted by the emulator even though
  it declares no crypto-erase support, so it proves nothing.
- Anything about real hardware: TRIM behaviour on a real SSD (the dm-crypt table and `fstrim`
  result were checked, not the SSD), speeds, SMART, USB-NVMe/USB-SATA bridge behaviour.
- Running the AppImage (the build host has no GTK and no FUSE 2); a build on Arch Linux itself;
  the GUI build. The Arch package version statement comes from the archlinux.org package page.
- NTFS as the outer volume filesystem of a hidden volume (no mkfs.ntfs in the test image). The live image has no
  dosfstools/exfatprogs; Debian 13 `mkfs.fat` and `mkfs.exfat` were injected through a read-only disk image (see `tests/vmtests.py`).
- The statement that a password change keeps the master key is from the VeraCrypt documentation.
- The original lab appendix (tests T1-T5 on `scsi_debug`) was produced by the author of the original
  manual; only parts of T3, T4 and T5 were repeated (see the appendix text). T1 and T2 were not.
- Hidden-volume protection was exercised on a raw device, not on a file container.

## Privacy

The original file contained no serial numbers, host names, user names, e-mails or IP addresses, so
nothing had to be removed; the logs contain only the synthetic names of the test VM (serials
`VCSATA1..3`, `VCNVME01`, the live image user), test passwords and no personal data.

## Donate

Support this project with Monero (XMR):

```
4BEb8AUfSwQbGaHSVnBn2sMkFsYvrA6Eq4UyEf3JtcEZJd9eSm96YiZZwMWunKq6fUZSuAomwY4P835ybppBxi3NRY2ncMY
```

## License

The text (HTML manuals, README, CHANGES) is licensed under CC BY 4.0, Copyright (c) 2026 cyberanchor
(see `LICENSE`). The scripts in `tests/` (`vmtests.py`, `vmd.py`, `validate.py`, `vct.py`) are
licensed under the MIT License (see `tests/LICENSE-MIT`).
