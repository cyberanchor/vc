# Corrections relative to the original manual

The original manual (Russian, written for VeraCrypt 1.26.29 on an ADATA SU650) is the first commit of this
repository, unchanged; `git log -p veracrypt-manual.ru.html` shows every correction as a separate commit.
This file lists them with: section, old text, new text, why, and how it was verified.

Verification references have the form `file:line` and point into `tests/logs/` (`vm-run.log` is the log of
`tests/vmtests.py`, a QEMU/KVM guest running the official VeraCrypt **1.26.31** console binary, Debian 13 live
image; lines starting with `#### CHECK` are PASS/FAIL results, `#### CMD` lines show the exact commands).
`tests/logs/vm-run.log.summary` lists all checks. Nothing below is claimed unless it appears in a log.

## A. The eight corrections that were requested

### 1. Section 9: password change silently set an EMPTY password

- Old: `printf '%s\n%s' "$OLD" "$NEW" | veracrypt -t --stdin --non-interactive -C "$DEV" --pim=... --new-pim=... --keyfiles=... --new-keyfiles=... --random-source=/dev/urandom`
- New: the interactive `veracrypt -t -C "$DEV" --random-source=/dev/urandom` with a table of the real prompts.
- Why: `--stdin` reads only the first line. The command reports success, but afterwards neither the old nor the "new"
  password opens the volume; the volume opens with an empty password plus the keyfile.
- Verified: bug reproduced on a file container (tests/logs/vm-run.log:3226,
  tests/logs/vm-run.log:3228). Prompt order observed:
  without `--keyfiles` on a keyfile volume: tests/logs/vm-run.log:3274; with `--keyfiles=F` on the command line
  (no keyfile prompt): tests/logs/vm-run.log:3368; volume without keyfiles (keyfile prompt absent, ends with
  "Enter new keyfile [none]"): tests/logs/vm-run.log:3465; changing keyfiles with `n`:
  tests/logs/vm-run.log:3414. After the interactive change the new password opens the volume,
  the old one and the empty one do not (tests/logs/vm-run.log:3290, tests/logs/vm-run.log:3314,
  tests/logs/vm-run.log:3338).
- Also added (new details found while testing): `-C --hash=X` selects the KDF used to open the volume
  (tests/logs/vm-run.log:3489), the new KDF is `--new-hash` (tests/logs/vm-run.log:3517);
  a note that old header backups keep the old password.

### 2. Section 11 step 4: `$PASS` used after `unset PASS`

- Old: step 4 and step 5 run `printf '%s' "$PASS" | veracrypt ... --mount ...` although step 3 ended with `unset PASS`.
- New: the password is read again with `read -rsp` before steps 4 and 5 and unset afterwards; `mkdir -p /mnt/vault` added before step 5.
- Verified: the original order fails (tests/logs/vm-run.log:4430), the corrected one mounts a PIM 31 volume
  (tests/logs/vm-run.log:4440).

### 3. Section 7: "TRIM may reach the SSD" / speed trade-off / `-m nokernelcrypto`

- Old: "VeraCrypt in kernel-crypto mode does not block TRIM ... discard may reach the SSD"; a warning that this is "a speed trade-off";
  advice to mount with `-m nokernelcrypto` to block it; `dmsetup table | grep veracrypt  # "allow_discards" → passes`.
- New: on Linux VeraCrypt creates the dm-crypt table without `allow_discards`; discard does not pass; commands to verify
  (`lsblk -D`, `dmsetup table`, `fstrim`); the speed paragraph and the nokernelcrypto advice are removed
  (`-m nokernelcrypto` is explained as unrelated: it switches to FUSE).
- Verified: tests/logs/vm-run.log:2899, tests/logs/vm-run.log:2907,
  tests/logs/vm-run.log:2915. Source: `src/Core/Unix/Linux/CoreLinux.cpp`, `dmCreateArgs` (1.26.31 tarball).
- Discrepancy documented in the manual: the official page "Trim Operation" says the opposite for Linux
  (excerpt: tests/logs/official-docs-excerpts.txt:192). The behaviour of the real SSD was not tested.

### 4. Section 5.4: `#` comment before the `\` line continuation

- Old: `--size=300G                            # размер скрытого тома \` (the backslash is inside the comment).
- New: the comment moved to its own line above the command; a warning box explains the failure.
- Verified: the old shape fails with "command not found" (tests/logs/vm-run.log:3857); the fixed shape passes all arguments;
  the fixed command creates a hidden volume (tests/logs/vm-run.log:3966).

### 5. Section 1.4: `make NOGUI=1` without wxWidgets

- Old: `make NOGUI=1    # консольный бинарь, без wxWidgets`
- New: `make WXSTATIC=1 NOGUI=1 WX_ROOT=<wxWidgets sources> wxbuild` followed by `make WXSTATIC=1 NOGUI=1` (as in the 1.26.31 `README.md`).
- Verified in a Debian 13 container with the 1.26.31 source tarball: the old command fails (tests/logs/build-1.4.log:20),
  the official recipe builds (tests/logs/build-1.4.log:49) and the binary prints 1.26.31 (tests/logs/build-1.4.log:68).
  Not verified: a build on Arch itself.

### 6. Version 1.26.29 → 1.26.31

- Changed: title, headings, download links and file names (AppImage, `setup.tar.bz2`, `--branch`), `--version` output, source/release links, notes.
  The signing key fingerprint is unchanged (`5069A233D55A0EEB174A5FC3821ACD02680D16DE`) and was verified.
- The title is now generic ("VeraCrypt 1.26.31 in Linux - build, hidden volumes, full command reference"); SU650 stays as an example.
- Only facts from the official release notes are cited (excerpts in `tests/logs/official-docs-excerpts.txt`): 1.26.29 (Argon2id, GHSA-jjcr-75w7-58jp / CVE-2026-54073,
  hidden-volume quick-format fix), 1.26.30 (CVE-2026-77372, descriptor leaks, GHSA-wf3r-pjv3-fcxx, `--stdin` empty-password rejection),
  1.26.31 (inherited descriptors/pipes, mount-point rule). CVE-2026-77372 is listed in the 1.26.30 notes (not 1.26.31).
- Verified: tests/logs/vm-run.log:1849; signatures of the 1.26.31 AppImage and `setup.tar.bz2` (tests/logs/gpg-verify.log:6) and SHA-256 sums match;
  the Arch package page showed 1.26.31-2 on 2026-12-16 (checked through the archlinux.org JSON API, not logged).

### 7. hdparm sections are SATA-only; new NVMe section 3a

- Old: sections 2, 3 (and the hdparm lines in 7 and 11) presented as universal.
- New: marked "SATA only" (notes in 2, 3, 11 and in the TOC); new section 3a (`nvme list`, `id-ctrl -H` sanicap/fna, `id-ns -H`, `nvme sanitize`
  `--sanact=2|4`, `nvme format --ses=1|2`, `blkdiscard`, USB-NVMe adapters allow only TRIM), adapted from the author's `nvme-secure-format.md`.
- Verified in QEMU: `nvme list`, `id-ctrl -H`, `id-ns -H`, LBAF extraction and `nvme format --ses=1` (tests/logs/vm-run.log:2719,
  tests/logs/vm-run.log:2731). NOT verifiable: `nvme sanitize` (the emulator has sanicap=0, tests/logs/vm-run.log:2691),
  `sanitize-log`, crypto erase, USB bridges, ATA Secure Erase (QEMU has no ATA Security: tests/logs/vm-run.log:2495).

### 8. `-d` is deprecated; use `-u` / `--unmount`

- The original text already used `-u` everywhere; a note box was added to 6.1 so that nobody switches to `-d`, and the behaviour of `-u` without
  an argument / with a mount point is documented.
- Verified: `veracrypt -t --help` prints `-d, --dismount ... Unmount volume (deprecated: use 'unmount')` (tests/logs/vm-run.log:1868); `-u /mnt/vault`
  unmounts the file system and the device (tests/logs/vm-run.log:3035); `-u /dev/mapper/veracrypt1` fails
  (tests/logs/vm-run.log:2927); `-d` still works (tests/logs/vm-run.log:3037).

## B. New errors and omissions found while testing

### 9. Section 5.4: ext4 on the outer volume under hidden-volume protection (new section 5.5)

- Old: "mount the OUTER volume with hidden-volume protection and create ext4 on it" (and the appendix said ext4 is created by mounting the outer volume without protection).
- New: section 5.5: the hidden volume's own filesystem first, then the protected mount (outer password, then hidden password), the virtual device is `/dev/loopN`
  (not `/dev/mapper`), and the outer filesystem must be FAT32 or exFAT, not ext4.
- Verified: `mkfs.ext4` on the protected outer volume fails with I/O errors (tests/logs/vm-run.log:4071);
  `mkfs.vfat -F 32` and `mkfs.exfat` work (tests/logs/vm-run.log:4135, tests/logs/vm-run.log:4281);
  writing into the hidden area is blocked (tests/logs/vm-run.log:4207) and the hidden data stays intact
  (tests/logs/vm-run.log:4365). NTFS was not tested.

### 10. Sections 6.2, 6.3, 11: the mount point must exist

- Old: `--mount "$DEV" /mnt/vault ...` with no `mkdir`.
- New: `mkdir -p /mnt/vault` (and `sudo mkdir -p "$MNT"` in the wrapper).
- Why/verified: 1.26.31 only creates default `/media/veracryptN` directories (release notes); a missing custom mount point fails
  (tests/logs/vm-run.log:2979). The wrapper scripts of 6.3 were run as an unprivileged user through sudo (tests/logs/vm-run.log:3077).

### 11. Section 3.4: `NULL` is an empty password; recovery from an interrupted erase

- New text: hdparm prints `security_password: ""` for `NULL` (tests/logs/vm-run.log:2511); `--security-disable` / `--security-unlock`
  are named for a disk left locked (option names confirmed in tests/logs/vm-run.log:2442; their effect could not be tested).

### 12. Section 10: CVE-2026-54073 scope

- Old: "in 1.26.6–1.26.24 there was a hidden-volume bug (zero sectors every 128 MiB, CVE-2026-54073) — use 1.26.29+".
- New: per the official notes: fixed in 1.26.29, listed under Windows, concerns the quick format of hidden volumes in **file containers**, affected versions
  1.26.6–1.26.28 (tests/logs/official-docs-excerpts.txt:103). Notes on 1.26.30/1.26.31 added; CVE IDs only where the notes give them.

### 13. Section 8: `fdisk -l` comment

- Old: `# "не содержит опознаваемой таблицы разделов"`; New: only the `Disk /dev/sdX: ...` lines, no `Disklabel type`, no partition list.
- Verified: output in the section 8 block of the log (tests/logs/vm-run.log:3101).

### 14. Section 5.3: devices with a partition table are refused

- Added a note: VeraCrypt refuses ("The selected device contains partitions"); run `wipefs -a` first. Verified: tests/logs/vm-run.log:2593.

### 15. Section 1.2: AppImage needs GTK 3 even for `-t`

- The AppImage is a GUI build; `ldd` on the extracted binary shows libgtk-3 and others missing on a console-only host (tests/logs/section-1.2-appimage.log:16);
  it bundles `libfuse.so.2`. Running the AppImage itself was not tested.

### 16. Section 1.3: `ldd` statement made precise

- The recipe of 1.3 was executed up to `ldd`; the only missing library on a host without FUSE 2 is `libfuse.so.2` (tests/logs/section-1.3-tarball.log:17).

### 17. Section 4.2: `--stdin` semantics

- Added: only the first line is read; since 1.26.30 empty/oversized passwords are rejected (release notes).

### 18. Section 9.2: header backup and restore (expanded)

- New: prompt order of `--backup-headers` (password, PIM, keyfiles, "hidden volume?", confirmation, file name) and the need for `--random-source` (otherwise 320 typed characters);
  `-m headerbak`; both restore variants.
- Verified: primary header area (first 128 KiB) zeroed → plain mount fails, `-m headerbak` works (tests/logs/vm-run.log:3669),
  restore from the external file and from the embedded copy (tests/logs/vm-run.log:3743,
  tests/logs/vm-run.log:3803).

### 19. New section 6.4: filesystem at creation time and mount options

- `--filesystem=ext2|ext3|ext4|FAT` at creation, `-m ro`, `--fs-options`; exfat/ntfs/btrfs need `mkfs.*`; `xfs` unknown (section "6/FS" of the log: tests/logs/vm-run.log:4488).

### 20. Section 10: `History.xml`

- The statement that the console version does not write `History.xml` was checked: no `~/.VeraCrypt`, no History/Configuration xml after mounting and unmounting (tests/logs/vm-run.log:4775).

### 21. Appendix (lab tests T1–T5)

- The original results come from the author of the original manual (1.26.29, `scsi_debug`). The appendix now says which parts were repeated on 1.26.31 (parts of T3, T4, T5) and
  that T1/T2 were not; the T5 side note was corrected (see item 9). Section 1.1 now says the Arch package version must be checked with `pacman -Si`.

## C. Items that were checked and found correct (no change)

- Argon2id parameters of 5.2 (`get_argon2_params` in `src/Common/Pkcs5.c`: PIM 12 → 416 MiB / 6, PIM 31 → 1024 MiB / 13, parallelism 1).
- `--hash=Argon2id` and `--encryption=AES` option names; `--create-keyfile`, `-l`, `-u <volume path or mount point>`.
- The AppImage/tarball names, the GPG key fingerprint and the 1.3 extraction recipe.
- The header layout statements (salt + encrypted header at the start, embedded backup header at the end): `-m headerbak` works after the first 128 KiB were zeroed.

## D. Not testable here

See README.md ("What could NOT be tested").
