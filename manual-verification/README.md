# How the manual was verified

The manual in the repository root ([README.md](../README.md)) is a corrected edition of an earlier manual written for
VeraCrypt 1.26.29 on an ADATA SU650 SATA SSD. Every command that could be tested was run for real in a virtual machine;
everything that could not be tested is marked in the manual and listed below. This directory holds the harness, the raw logs
and the list of corrections.

| File | Content |
|---|---|
| `CHANGES.md` | Every correction: section, old text, new text, why, how it was verified (with log line references). |
| `vmtests.py` | The test harness: boots the live system in QEMU/KVM, drives its shell with pexpect, runs the manual's commands and records PASS/FAIL checks. |
| `vct.py`, `vmd.py` | The small guest driver used by `vmtests.py`, and the exploration daemon used while writing it. |
| `Containerfile`, `run-vm.sh`, `mkinject.sh`, `build-1.4.sh` | The test container, the runner, the helper that injects `mkfs.fat`/`mkfs.exfat`, and the section 1.4 build test. |
| `check-readme-commands.py` | Compares the command blocks of the old HTML manual with the fenced blocks of the new README.md. |
| `logs/` | The raw logs (see below). |

## Versions

- VeraCrypt **1.26.31** (released 2 November 2026; signing key `5069A233D55A0EEB174A5FC3821ACD02680D16DE`), the official console binary.
- Guest: a Debian 13 live image (kernel 6.12.121+deb13-amd64) with the official VeraCrypt 1.26.31 console binary, `hdparm` and `nvme-cli`,
  booted by direct kernel boot in QEMU/KVM (SeaBIOS, i440FX; see the DMI lines at the start of `logs/vm-run.log`) with the serial console as the only interface.
- Test disks: three AHCI/SATA disks (2 GiB, 1 GiB, 1 GiB) and one emulated NVMe disk (1 GiB), raw sparse files.
- Section 1.4 build: Debian 13 container, static wxWidgets 3.2.6, the 1.26.31 source tarball.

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

New errors found while testing, all fixed:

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

- `vmtests.py` drives the guest shell with pexpect: it runs the manual's commands (device names
  looked up by serial number, passwords typed at the `read -rsp` prompts, interactive VeraCrypt prompts
  answered and logged). It records PASS/FAIL checks; the result is in `logs/vm-run.log`
  and `logs/vm-run.log.summary`. `vmd.py` is the small exploration daemon used earlier.
- Section 1.2/1.3: the official AppImage and `setup.tar.bz2` were downloaded, GPG signatures and
  SHA-256 sums verified, the tarball recipe of 1.3 was executed up to `ldd` (`logs/gpg-verify.log`,
  `logs/section-1.2-appimage.log`, `logs/section-1.3-tarball.log`).
- Section 1.4: the 1.26.31 source tarball was built in a Debian 13 container with a static wxWidgets 3.2.6,
  both the failing `make NOGUI=1` and the working official recipe (`logs/build-1.4.log`).
- Facts about releases and TRIM come from the official release notes and documentation pages
  (excerpts in `logs/official-docs-excerpts.txt`).
- The Markdown manual contains exactly the verified command blocks: `check-readme-commands.py` extracts every `<pre>`
  block of the former HTML manual (`git show c9df148:manual/veracrypt-manual.en.html`) and every fenced block of
  `README.md` and compares them byte for byte; output in `logs/readme-command-check.log`. Blocks that exist only in
  the README (added when the NVMe guide and the tools were merged in) are listed there and were not part of the VM runs.
  Run it from the repository root: `python3 manual-verification/check-readme-commands.py README.md`.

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
  dosfstools/exfatprogs; Debian 13 `mkfs.fat` and `mkfs.exfat` were injected through a read-only disk image (see `vmtests.py`, `mkinject.sh`).
- The statement that a password change keeps the master key is from the VeraCrypt documentation.
- The original lab appendix (tests T1-T5 on `scsi_debug`) was produced by the author of the original
  manual; only parts of T3, T4 and T5 were repeated (see the appendix text). T1 and T2 were not.
- Hidden-volume protection was exercised on a raw device, not on a file container.
- The blocks added to the README when the NVMe guide and the tools were merged (see CHANGES.md, section E) were not run in this harness;
  the tools themselves are tested with the ISO test suite (`iso/tests/`, results in `iso/docs/TESTING.md`).

## Privacy

The original file contained no serial numbers, host names, user names, e-mails or IP addresses, so
nothing had to be removed; the logs contain only the synthetic names of the test VM (serials
`VCSATA1..3`, `VCNVME01`, the live image user), test passwords and no personal data.

## License

The text (README.md in this directory and in the repository root, CHANGES.md) is licensed under CC BY 4.0
([LICENSE-CC-BY-4.0](../LICENSE-CC-BY-4.0)); the scripts in this directory are licensed under the MIT License ([LICENSE](../LICENSE)).
