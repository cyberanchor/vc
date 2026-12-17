# VeraCrypt on Linux: manual, tools and live ISO

A field manual for [VeraCrypt](https://veracrypt.io) 1.26.31 on Linux from the console (build, whole-disk AES + Argon2id volumes, hidden volumes, mounting, password change, header backup, SATA and NVMe secure erase, TRIM) and the tools and the live ISO built around it. Every command of the manual that could be tested was run for real in a virtual machine; what could not be tested is marked in the text and listed in [manual-verification/](manual-verification/).

This repository has four parts:

| Part | What it is |
|---|---|
| **The manual** | This file, from the table of contents below to the end. |
| [tools/](tools/) | Self-contained single-file bash tools; each one can be copied alone and has `--help` and `--version`: [`vcnvme`](tools/vcnvme) (NVMe secure erase + VeraCrypt volumes), [`diskaudit`](tools/diskaudit) (strictly read-only health report of a disk), [`sdinfo`](tools/sdinfo) (SD/eMMC CID/CSD decoder with a fake-card hint), [`disk-rw`](tools/disk-rw) (lift the read-only flag of one disk), [`rescue-help`](tools/rescue-help) (recovery tools by category, one example each), [`install-veracrypt-arch.sh`](tools/install-veracrypt-arch.sh) (verified install of the official console binary on Arch Linux). |
| [iso/](iso/) | The sources of the **vcnvme-live** ISO: a minimal Debian 13 console live system for offline disk recovery, disk audit, secure erase and VeraCrypt. It boots to a root console, has no network at all and does not touch any attached disk unless you run a command that does (no automount, no swap, no RAID/LVM assembly, no fsck); the boot menu has default, load-to-RAM and forensic (all disks read-only) entries; BIOS, UEFI and UEFI Secure Boot. Documentation: [iso/README.md](iso/README.md). Ready-made ISOs and checksums: the [Releases page](https://github.com/cyberanchor/vc/releases). |
| [manual-verification/](manual-verification/) | How the manual was verified: the QEMU/KVM harness, the raw logs and [CHANGES.md](manual-verification/CHANGES.md) with every correction against the original text. |

## Contents

- [About this manual](#about-this-manual)
- [1. The binary for Arch Linux: options from simple to complex](#1-the-binary-for-arch-linux-options-from-simple-to-complex)
- [2. SATA SSD (example: ADATA SU650): what this disk is and what to do with it](#2-sata-ssd-example-adata-su650-what-this-disk-is-and-what-to-do-with-it)
- [3. SATA: disk preparation — checks → wipefs → Secure Erase](#3-sata-disk-preparation--checks--wipefs--secure-erase)
- [3a. NVMe: erasing the disk and preparation (instead of sections 2–3)](#3a-nvme-erasing-the-disk-and-preparation-instead-of-sections-23)
- [4. Secrets: password + keyfiles](#4-secrets-password--keyfiles)
- [5. Creating the volume: AES + Argon2id on a raw device](#5-creating-the-volume-aes--argon2id-on-a-raw-device)
- [6. ext4 inside the volume and mounting from the console](#6-ext4-inside-the-volume-and-mounting-from-the-console)
- [7. TRIM: how to check that it does not reach the SSD](#7-trim-how-to-check-that-it-does-not-reach-the-ssd)
- [8. Checking stealth after creation](#8-checking-stealth-after-creation)
- [9. Maintenance: changing the password, header backup](#9-maintenance-changing-the-password-header-backup)
- [10. Safe-use checklist](#10-safe-use-checklist)
- [11. Ready-made scheme: one SSD — one volume — one ext4 (white noise, no hidden volumes)](#11-ready-made-scheme-one-ssd--one-volume--one-ext4-white-noise-no-hidden-volumes)
- [Appendix. Lab tests on a virtual "SSD"](#appendix-lab-tests-on-a-virtual-ssd)
- [Sources](#sources)
- [Donate](#donate)
- [License](#license)

## About this manual

This manual is based on the source code and documentation of VeraCrypt 1.26.31 (released 2 November 2026). The commands were checked with the official console binary 1.26.31 in a QEMU/KVM virtual machine; whatever cannot be checked in a virtual machine (for example ATA Secure Erase on a real SATA SSD) is marked in the text. The ADATA SU650 in section 2 is only an example of a SATA SSD. Commands with `/dev/sdX` destroy data irreversibly — read section 3.1 first (identify the disk twice, by serial number).

## 1. The binary for Arch Linux: options from simple to complex

### 1.1. The official Arch repository (easiest)

VeraCrypt is in the official **extra** repository — no AUR needed (on 2026-12-16 it was 1.26.31-2; `pacman -Si veracrypt` shows the current version):

```bash
# install
sudo pacman -Syu veracrypt
veracrypt --version          # VeraCrypt 1.26.31
```

### 1.2. Portable AppImage from GitHub (the best "portable")

The AppImage is built universally and carries a matching FUSE library (see the 1.26.29 release notes: "bundle a matching FUSE library"; checked: the unpacked image contains `libfuse.so.2`). Only the `fuse` kernel module is needed (present in the stock Arch kernel; check with `modprobe fuse`). The AppImage is a GUI build dynamically linked with GTK 3: on a machine without `gtk3` it will not start even with `-t` (checked with `ldd` on the unpacked image; running the AppImage itself was not tested — the test machine has no GTK and no FUSE 2).

```bash
# download + verify the signature
curl -LO https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_1.26.31/VeraCrypt-1.26.31-x86_64.AppImage
curl -LO https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_1.26.31/VeraCrypt-1.26.31-x86_64.AppImage.sig
gpg --keyserver keyserver.ubuntu.com --recv-keys 5069A233D55A0EEB174A5FC3821ACD02680D16DE
gpg --verify VeraCrypt-1.26.31-x86_64.AppImage.sig VeraCrypt-1.26.31-x86_64.AppImage

chmod +x VeraCrypt-1.26.31-x86_64.AppImage
./VeraCrypt-1.26.31-x86_64.AppImage --version   # GUI build: the CLI works (flag -t as the first argument), but it needs GTK 3 too
```

### 1.3. Console only, no installation (generic tarball)

The official `veracrypt-1.26.31-setup.tar.bz2` is a makeself archive with a ready console binary. It is **not fully static**: it pulls only `glibc`, `libstdc++`/`libgcc` and `libfuse.so.2` (checked with `ldd` on 1.26.31: the only library not found is `libfuse.so.2`). On Arch the FUSE2 library is installed by the `fuse2` package.

```bash
sudo pacman -S fuse2                      # libfuse.so.2 (this is NOT fuse3!)
curl -LO https://github.com/veracrypt/VeraCrypt/releases/download/VeraCrypt_1.26.31/veracrypt-1.26.31-setup.tar.bz2
tar -xjf veracrypt-1.26.31-setup.tar.bz2
./veracrypt-1.26.31-setup-console-x64 --noexec --target vcx   # unpack WITHOUT running the installer
# inside vcx/veracrypt_install_console_x64.sh there is a nested tar.gz (find the gzip magic 1f 8b 08)
python3 -c "d=open('vcx/veracrypt_install_console_x64.sh','rb').read();i=d.find(b'\x1f\x8b\x08');open('pkg.tar.gz','wb').write(d[i:])"
tar -xzf pkg.tar.gz
./usr/bin/veracrypt --version        # VeraCrypt 1.26.31 — portable
```

On an Arch host the whole 1.3 procedure (signature check against the pinned key, unpacking **without** running the installer, installing only the binary as `/usr/local/bin/veracrypt`) is scripted in [tools/install-veracrypt-arch.sh](tools/install-veracrypt-arch.sh) (`sudo ./install-veracrypt-arch.sh`, `--extract-only`, `--uninstall`, `--help`). The live ISO of this repository ships the same console binary already.

> **Note**
>
> **About "fully static / musl":** there is **no** official static or musl build. The console binary does not depend on wxWidgets anyway (only glibc/libstdc++/libfuse) — in practice it moves between distributions. Fully static linking (glibc+libfuse) is not supported by the project; a musl build is possible in theory (the sources are C/C++17 + yasm), but there is no official recipe and it is untested. The practical choice is the AppImage or a console binary built with your own hands (1.4).

### 1.4. Building from source on Arch (your own console binary)

```bash
sudo pacman -S --needed base-devel git yasm pkgconf fuse2 pcsclite
git clone --depth 1 --branch VeraCrypt_1.26.31 https://github.com/veracrypt/VeraCrypt.git
# you need the SOURCE CODE of wxWidgets 3.x (not a package), e.g. wxWidgets-3.2.6.tar.bz2 from github.com/wxWidgets/wxWidgets/releases
tar -xjf wxWidgets-3.2.6.tar.bz2
cd VeraCrypt/src
make WXSTATIC=1 NOGUI=1 WX_ROOT=/path/to/wxWidgets-3.2.6 wxbuild   # 1) static wxWidgets without GUI → ./wxrelease
make WXSTATIC=1 NOGUI=1                                             # 2) the console binary: Main/veracrypt
./Main/veracrypt --version                                          # VeraCrypt 1.26.31
```

> **Warning**
>
> **Why not just `make NOGUI=1`:** the first edition of this manual had the command `make NOGUI=1` "without wxWidgets". It does not work: `NOGUI` only disables VeraCrypt's own GUI code, but the Makefile still calls `wx-config` and includes the `wx/wx.h` headers. Without an installed wxWidgets the build fails with `wx-config: No such file or directory` and `fatal error: wx/wx.h: No such file or directory`. The official way to build the console version (`README.md` in the source root) is the two commands above: `wxbuild` builds a static wxWidgets from source (`WX_ROOT` is the directory with it), then `make WXSTATIC=1 NOGUI=1` links it into the binary. The path to the sources must not contain spaces. Checked on Debian 13 (container, wxWidgets 3.2.6, 8 cores, a few minutes): the resulting `Main/veracrypt` prints `VeraCrypt 1.26.31`, and `ldd` shows only `libfuse.so.2`, `libstdc++`, `libgcc_s`, `libc`, `libm`. Not checked: a build on Arch itself and the GUI variant (`make WXSTATIC=1`, which also needs GTK 3 and its headers).

The sources also contain an official Arch template: `src/Build/Packaging/arch/PKGBUILD.release.in` (`make pkgbuild-release` → `makepkg`); it builds the universal binary (GUI + text mode) against the system `wx-config`, not a console-only build. For packaging there is also a CMake path (`-DNOGUI=TRUE` — console, `VC_WITH_FUSE3=ON` — link against FUSE3).

## 2. SATA SSD (example: ADATA SU650): what this disk is and what to do with it

> **Note**
>
> **SATA only.** Sections 2, 3 and the `hdparm` checks in section 7 apply to SATA/ATA disks (`/dev/sdX`, connected directly by SATA). For NVMe disks the `hdparm --security-*` commands do not work — use section 3a (`nvme sanitize` / `nvme format`). The table below describes the SU650 as an example; its data about the controller and NAND come from third-party reviews (see "Sources") and were not verified. **ATA Secure Erase cannot be tested in a virtual machine** (the QEMU emulator does not implement the ATA Security feature set), so the commands of section 3.4 were not run on a real disk.

| Parameter | SU650 | What it means for us |
|---|---|---|
| Interface / form factor | SATA III 6 Gbit/s, 2.5" | an ordinary SATA disk `/dev/sdX`, ATA commands work directly |
| Controller | Silicon Motion SM2258XT | supports ATA SECURITY ERASE (check with `hdparm`) |
| DRAM | none (DRAM-less) | the translation table is kept in NAND — all the more reason for Secure Erase |
| NAND | 3D TLC (Micron, 32/64 layers) | — |
| TRIM | supported (Data Set Management) | see section 7 — checking and consequences |
| Hardware encryption | TCG Opal / SED — **none** | nothing to enable/disable; the marketing "AES" is internal NAND scrambling by the controller, the key stays with the controller and is not available to the user |
| Secure Erase | present in the controller (SM2258XT) | erases ALL NAND, including the spare area (overprovisioning) and the scrambling key |

### What to do on Linux to make the disk "invisible" and free of metadata

1. **ATA Secure Erase (Enhanced is better)** — the only way to really erase all NAND cells (including the spare blocks hidden from the OS, where the FTL could have kept copies of old plaintext data). After that the disk reads as zeros.
2. **Create the VeraCrypt volume on the raw device `/dev/sdX`**, NOT on the partition `/dev/sdX1`. Then the disk has no MBR/GPT, no partition table and no file systems at all — zero metadata (official documentation: the partition table is not modified when a volume is created, but if it is never created, the disk holds only random bytes).
3. **Full format (without `--quick`)** — VeraCrypt writes random data over the whole capacity: the whole disk becomes statistically indistinguishable from one wiped with random noise.
4. **Keep keyfiles off the disk** (USB/another medium), the password only in your head.

> **Warning**
>
> **An honest caveat:** the disk will never become absolutely "invisible". Still visible: ATA IDENTIFY (model/serial/firmware), SMART attributes (power-on hours, wear counter, temperature — they change with writes), the controller's logs. What becomes invisible: the data, file systems, the partition table and any encryption signatures. An expert will describe solid high-entropy noise as "probably encrypted or wiped", but proving that it belongs to VeraCrypt from the disk contents is impossible.

## 3. SATA: disk preparation — checks → wipefs → Secure Erase

For SATA disks only; for NVMe see section 3a.

### 3.1. Identify the disk (TWICE!)

```bash
# list the disks: look for the SU650 by model/serial
lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
lsblk -f /dev/sdX                    # which file systems/partitions exist
cat /sys/block/sdX/device/model     # should be SU650
hdparm -I /dev/sdX | grep -E "Model|Firmware|Serial"
```

> **Warning**
>
> **Danger:** all further commands irreversibly destroy the data on `/dev/sdX`. Make sure the device letter is the right one (by serial number!) and that the disk is not mounted.

### 3.2. Check the disk's capabilities

```bash
# TRIM
hdparm -I /dev/sdX | grep -i trim
lsblk -D /dev/sdX                    # columns DISC-GRAN / DISC-MAX (0B = discard not advertised)

# ATA Security / Secure Erase support
hdparm -I /dev/sdX | grep -iE "security|erase|frozen"
#   "Security: ... supported: enhanced erase" — good
#   "frozen" — the erase command will be rejected (see 3.4)
#   "not locked / not frozen" — you can erase
```

### 3.3. Erase metadata and old structures

```bash
sudo -i                              # all further commands as root
umount /dev/sdX* 2>/dev/null || true
wipefs -a /dev/sdX                   # remove file system / partition table signatures
```

### 3.4. ATA Secure Erase (Enhanced)

```bash
# a temporary security password, then erase. hdparm treats the string NULL as an EMPTY password
# (checked: hdparm prints security_password: ""); your own password works too — then use it in both commands:
hdparm --user-master u --security-set-pass NULL /dev/sdX
hdparm --user-master u --security-erase-enhanced NULL /dev/sdX     # if enhanced is not supported:
# hdparm --user-master u --security-erase NULL /dev/sdX

# check: after erasing the disk reads as zeros, security = "not enabled"
hdparm -I /dev/sdX | grep -iE "security|erase"
dd if=/dev/sdX bs=1M count=1 status=none | od -An -tx1 | head -2   # should be zeros
```

> **Warning**
>
> **If the erase was interrupted** and the disk is left with a security password set (`hdparm -I` shows "Security: enabled/locked"), remove the password with the same password: `hdparm --user-master u --security-disable NULL /dev/sdX` (if it is locked, first `--security-unlock NULL`). These commands were not tested in the virtual machine (no ATA Security there).

> **Warning**
>
> **If `frozen`:** the BIOS/UEFI froze the disk. Options: (a) on a laptop — `systemctl suspend` and wake it up, then repeat; (b) hot-replug the SATA cable; (c) change the SATA mode in the BIOS. **If the disk is in a USB enclosure:** most JMicron/ASMedia bridges block ATA Security commands — connect the disk directly by SATA.

> **Note**
>
> **Why do this before VeraCrypt:** Secure Erase also reaches old copies of pages in the spare NAND area. A VeraCrypt volume on top of a "zeroed" disk with a full format ends up as perfectly uniform random noise over the whole surface, without any remnants of the disk's previous life.

## 3a. NVMe: erasing the disk and preparation (instead of sections 2–3)

For NVMe SSDs (`/dev/nvme0n1`) the `hdparm --security-*` commands of section 3 are **not suitable**: NVMe has its own erase commands — `nvme sanitize` and `nvme format` (package `nvme-cli`). The other sections (4–6, 8–11) apply unchanged if you substitute `DEV=/dev/nvme0n1` (NVMe partitions are named `nvme0n1p1`, not `sdX1`; in the checks use `ls "$DEV"*`). All commands below are run as root and **destroy data irreversibly**. The tool [`vcnvme`](tools/vcnvme) (also preinstalled on the live ISO) automates the whole chain — see 3a.5; this section explains what happens underneath.

### 3a.1. Find the right disk (twice, by serial number)

```bash
pacman -S --needed nvme-cli
nvme list                                   # Node, SN, Model, size
lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
findmnt -rno SOURCE / ; swapon --show       # the system disk and swap: do not touch them!
CTRL=/dev/nvme1          # controller (character device): sanitize, id-ctrl — use your own number
DEV=/dev/nvme1n1         # namespace (block device): format and VeraCrypt
```

The `nvmeX` numbers may change between boots: compare them with `nvme list` before every session.

A stable name by model and serial number (useful to compare with the label on the disk):

```bash
ls -l /dev/disk/by-id/ | grep nvme-         # model_serial -> nvmeXn1
```

If the system was not updated for a long time and you do not want to update it just for `nvme-cli`, install the matching pair of packages from the Arch Linux Archive (the versions below are the ones the author used; check the archive for what matches your system):

```bash
pacman -U https://archive.archlinux.org/packages/l/libnvme/libnvme-1.16.1-2-x86_64.pkg.tar.zst \
          https://archive.archlinux.org/packages/n/nvme-cli/nvme-cli-2.16-1-x86_64.pkg.tar.zst
```

The VeraCrypt console binary is needed later: see 1.1–1.4, or [tools/install-veracrypt-arch.sh](tools/install-veracrypt-arch.sh).

### 3a.2. What the disk can do (check BEFORE erasing)

```bash
nvme id-ctrl -H "$CTRL" | grep -A4 -iE '^sanicap|^fna'
#  sanicap [0:0] Crypto Erase Sanitize Supported   → --sanact=4 is possible
#          [1:1] Block Erase Sanitize Supported    → --sanact=2 is possible
#          [2:2] Overwrite Sanitize Supported      → --sanact=3 is possible (slow, wears the NAND)
#  fna     [2:2] Crypto Erase Supported as part of Secure Erase → format --ses=2 is possible
nvme list-ns "$CTRL"                                # there should be exactly one namespace
nvme id-ns -H "$DEV" | grep -E 'LBA Format|in use'  # sector sizes; "in use" = the current one
nvme id-ns -H "$DEV" | grep -A3 -i dlfeat           # what is read after erasing (zeros or not)
lsblk -D "$DEV"                                     # TRIM: DISC-MAX != 0B
```

### 3a.3. Remove old signatures

```bash
umount "$DEV"* 2>/dev/null || true
wipefs -a "$DEV"p* 2>/dev/null || true    # partition signatures (if any)
wipefs -a "$DEV"                          # the partition table and signatures of the whole disk
```

### 3a.4. Hardware erase (choose ONE option)

**A. Sanitize — the best option.** It erases the whole controller, including the spare area (overprovisioning) and the caches; if power is lost, the erase continues after power-on.

```bash
nvme sanitize "$CTRL" --sanact=2        # Block Erase: physically erases the NAND blocks (preferred)
# or, if Block Erase is not supported:
nvme sanitize "$CTRL" --sanact=4        # Crypto Erase: changes the disk's internal key
watch -n 2 "nvme sanitize-log $CTRL"    # wait for: SPROG 65535 and SSTAT "completed successfully"
```

While sanitize runs, do not power off or suspend the machine; the disk answers with errors in the meantime — this is normal.

**B. If sanitize is not supported — `nvme format` with Secure Erase:**

```bash
LBAF=$(nvme id-ns -H "$DEV" | sed -n 's/^LBA Format *\([0-9]*\).*in use.*/\1/p')   # the current format
echo "LBAF=$LBAF"                       # should be a number (usually 0)
nvme format "$DEV" --lbaf="$LBAF" --ses=1   # User Data Erase (10 seconds to press Ctrl-C; --force removes the pause)
# or (if fna [2:2] = 1):
nvme format "$DEV" --lbaf="$LBAF" --ses=2   # Cryptographic Erase
```

Optionally switch to 4 KiB sectors if they appear in the `LBA Format` list of 3a.2: `nvme format "$DEV" --lbaf=N --ses=1` (N = the number of that format). VeraCrypt supports 512- and 4096-byte sectors; write the sector size down (`blockdev --getss "$DEV"`).

**C. The disk supports neither A nor B:** `blkdiscard -f "$DEV"`. Then the VeraCrypt full format (section 5.3) overwrites the whole capacity.

```bash
nvme ns-rescan "$CTRL"
dd if="$DEV" bs=1M count=8 status=none | od -An -tx1 -v | sort | uniq -c | sort -rn | head -3
lsblk -f "$DEV"; ls "$DEV"*             # no file systems and no partitions nvmeXn1pY
```

After Block Erase or format you usually read zeros (or FF — see DLFEAT); after Crypto Erase random bytes may be read — that is also normal.

> **Warning**
>
> **NVMe through a USB adapter** (the disk appears as `/dev/sdX`): USB↔NVMe bridges (JMicron, Realtek, ASMedia) usually **do not pass** `nvme sanitize` and `nvme format`; `hdparm --security-*` does not apply to NVMe either. Only TRIM (`blkdiscard`) reliably goes through such an adapter. If the disk is new and never held data, hardware erase is not needed — the VeraCrypt full format (section 5.3) is enough. If it held data, connect the disk directly to an M.2 slot (or to a Thunderbolt enclosure, where it appears as `/dev/nvmeX`), do 3a.4, then put it back into the adapter. Do not change the LBA format after the volume has been created.

Practical notes for a USB adapter:

- **The disk is new and held no data:** hardware erase is not needed; the VeraCrypt full format (section 5.3) with `DEV=/dev/sdX` overwrites the whole capacity with random data. Optionally run `blkdiscard -f /dev/sdX` first if `lsblk -D` shows a `DISC-MAX` other than `0B`.
- **The disk held data before:** do 3a.4 in an M.2 slot or a Thunderbolt enclosure, then put it back into the adapter.
- Write down the sector size: `blockdev --getss /dev/sdX`.
- A full format over USB is slow. Plug the laptop into mains power, connect the adapter straight into a USB 3 port (no hub) and watch the temperature. If the adapter drops out in the middle of the format, create the volume again.

Health and temperature through the bridge (`-d` selects the bridge type if smartctl says "Unknown USB bridge"):

```bash
smartctl -a /dev/sdX            # if "Unknown USB bridge": -d sntrealtek | -d sntjmicron | -d sntasmedia
watch -n 10 "smartctl -A /dev/sdX | grep -i temp"
```

> **Note**
>
> **What was checked:** in QEMU with an emulated NVMe (`manual-verification/logs/`) these were run: `nvme list`, `id-ctrl -H`, `id-ns -H`, extracting `LBAF`, `nvme format --ses=1` (the marker was erased, zeros are read), `blkdiscard`. The emulator does not support `nvme sanitize` (`sanicap = 0`, the command is rejected), so sanitize and `sanitize-log` were not tested on a real disk; the emulator accepts `--ses=2` although `fna` declares Crypto Erase unsupported — that case is not representative either.

### 3a.5. After the erase: the same workflow, and `vcnvme`

Once the disk is clean, sections 4–9 apply unchanged with `DEV=/dev/nvme1n1` (or whatever 3a.1 showed): keyfiles (4.1), the whole-disk volume (5.3), ext4 inside (6.1), everyday mounting (6.2), password change (9.1), stealth check (8). The SATA-only steps are replaced by 3a.4; the TRIM statement of section 7 is the same for NVMe.

[`vcnvme`](tools/vcnvme) wraps exactly these steps in one console tool (it needs root, `nvme-cli` for NVMe disks and the VeraCrypt console binary for volumes). Everything that destroys data makes you type the disk's serial number, busy and read-only disks are refused, and only whole disks are accepted:

```bash
vcnvme list                                  # disks and whether they are in use
vcnvme info nvme0n1                          # model, serial, what the disk can do (sanitize/format/TRIM)
vcnvme erase nvme0n1                         # hardware erase: sanitize, else format, else discard
vcnvme create nvme0n1 --keyfile /mnt/usb/keyfile.dat --pim 12
vcnvme mount nvme0n1 /mnt/vault --keyfile /mnt/usb/keyfile.dat --pim 12
vcnvme umount /mnt/vault
vcnvme passwd nvme0n1 --keyfile /mnt/usb/keyfile.dat
vcnvme check nvme0n1                         # stealth check (section 8)
```

## 4. Secrets: password + keyfiles

> **Note**
>
> **"5 passwords as in LUKS": no.** VeraCrypt has **no key slots** — one header, one password (+PIM, +keyfiles). Ways to strengthen it and their analogues:
>
> - **Password + N keyfiles** (recommended) — a second factor, kept on a USB stick;
> - **Outer + hidden volume = two passwords** — two independent headers in one device; the hidden volume additionally gives plausible deniability (see 5.4);
> - if you specifically need independent password slots as in LUKS2, that is a different tool, and LUKS leaves an open `LUKS2` header on the disk, which breaks stealth; it does not fit our scenario.

### 4.1. Create keyfiles (not on this same disk!)

```bash
# two independent keyfiles: one on a USB stick, one on the machine (or in a password store)
veracrypt -t --create-keyfile /mnt/usb/keyfile_a.dat --random-source=/dev/urandom
veracrypt -t --create-keyfile /root/.local/share/keys/keyfile_b.dat --random-source=/dev/urandom
chmod 600 /mnt/usb/keyfile_a.dat /root/.local/share/keys/keyfile_b.dat
sha256sum /mnt/usb/keyfile_a.dat /root/.local/share/keys/keyfile_b.dat   # for an integrity check
```

VeraCrypt uses the first 1 MiB of each file; the size is not critical. Losing or changing any keyfile = losing access to the volume (keep a backup in a safe place).

### 4.2. The password

A long passphrase (6–8 random words, diceware will do). Passing the password to commands with `-p` is undesirable (visible in `ps` and in the history) — use `--stdin`: `read -rsp 'Password: ' PASS; printf '%s' "$PASS" | veracrypt -t --stdin ...`. `--stdin` reads **only the first line** of standard input — one password. You cannot pass "old and new password" through it (see section 9). Since 1.26.30 an empty/oversized password in `--stdin` is rejected (release notes).

## 5. Creating the volume: AES + Argon2id on a raw device

### 5.1. About "AES + Argon2id + BLAKE2b"

VeraCrypt 1.26.29 added **Argon2id** (RFC 9106) as an alternative KDF (for non-system volumes). You do not need to choose a separate "BLAKE2b-512": **Argon2id uses BLAKE2b internally** (see the Argon2id page of the documentation). Result: `--encryption=AES` (AES-256-XTS) + `--hash=Argon2id` = exactly the combination you asked for. In the PBKDF2 path the PRF list has HMAC-BLAKE2s-256, HMAC-SHA-512 and others, but with Argon2id no hash is selected — it is built in.

### 5.2. PIM parameters for Argon2id (from the source, `get_argon2_params`)

| PIM | Memory (m\_cost) | Iterations (t\_cost) | Comment |
|---|---|---|---|
| 0 | 416 MiB | 6 | default (PIM=0 → 12) |
| 12 | 416 MiB | 6 | default |
| 31 | **1024 MiB (maximum)** | 13 | maximum memory without extra iterations — "the coolest" |
| >31 | 1024 MiB (cap) | 13 + (PIM−31) | memory no longer grows, only time grows |

Formula: `m_cost = min(64 + (PIM−1)×32 MiB, 1024 MiB)`; parallelism is fixed = 1. You must remember the PIM: it is not guessed automatically when mounting.

### 5.3. Creating the volume on the whole disk (full format, no partition table)

```bash
# 1) set the variables
DEV=/dev/sdX
PIM=31                                   # maximum Argon2id memory (needs >1 GiB of free RAM when mounting)
K1=/mnt/usb/keyfile_a.dat
K2=/root/.local/share/keys/keyfile_b.dat

# 2) create the volume (AES-256-XTS + Argon2id, whole disk, full format)
read -rsp 'New password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --create "$DEV" \
  --volume-type=normal \
  --encryption=AES \
  --hash=Argon2id \
  --pim="$PIM" \
  --keyfiles="$K1,$K2" \
  --filesystem=none \
  --random-source=/dev/urandom
unset PASS
```

> **Note**
>
> **What happens:** the header (512 bytes: salt + an encrypted XTS block with the "VERA" magic inside) is written to the start of the device, the backup copy to the last 128 KiB, and all the remaining capacity is filled with random data (encrypting zeros with a temporary key). No MBR/GPT and no file system remain on the disk. **Do not use `--quick`:** it leaves old data in the data area.

If a partition table is left on the device, VeraCrypt refuses to create the volume: "Error: The selected device contains partitions … remove all partitions" (checked). First run `wipefs -a /dev/sdX` (section 3.3; for NVMe — 3a.3).

A full format of a terabyte disk runs at the SU650's write speed (hundreds of MB/s in the SLC cache, then \~100–150 MB/s) — that is hours. Run it in `tmux`/`screen` or at the console.

### 5.4. (Optional) Hidden volume — a second password + deniability

The order from the official CLI help: an outer volume without a file system and without quick → the hidden one inside → mount the outer volume with hidden-volume protection → create a file system on the outer one → fill the outer one with "decoy" data.

```bash
# the outer volume was already created in 5.3 (no file system, full format)
# the hidden volume (its own password/keyfiles):
# the size of the hidden volume is set by --size (do not put a comment inside the command, see below)
read -rsp 'Hidden volume password: ' HPASS; echo
printf '%s' "$HPASS" | veracrypt -t --stdin --non-interactive \
  --create "$DEV" \
  --volume-type=hidden \
  --size=300G \
  --encryption=AES --hash=Argon2id --pim="$PIM" \
  --keyfiles="$K1,$K2" \
  --filesystem=none --random-source=/dev/urandom
unset HPASS
```

> **Warning**
>
> **An error of the first edition:** there the line `--size=300G # hidden volume size \` contained a comment *before* the backslash. In bash `#` turns the rest of the line (including the `\`) into a comment, the line is not continued, and the next line runs as a separate command: `--encryption=AES: command not found` (reproduced, `manual-verification/logs/`). Put comments on a separate line above the command or after the last line that has no `\`.

### 5.5. What to do after creating the hidden volume (checked on 1.26.31)

```bash
# 1) the hidden volume's file system: open it with its own password, create ext4, put the data in
read -rsp 'Hidden volume password: ' HPASS; echo
printf '%s' "$HPASS" | veracrypt -t --stdin --non-interactive \
  --mount "$DEV" --filesystem=none --pim="$PIM" --keyfiles="$K1,$K2"
unset HPASS
mkfs.ext4 -m 0 -L hidden /dev/mapper/veracrypt1
mkdir -p /mnt/vault; mount /dev/mapper/veracrypt1 /mnt/vault     # ... put the secret files in ...
umount /mnt/vault; veracrypt -t -u "$DEV"

# 2) mount the OUTER volume with hidden-volume protection: it asks for the outer password first, then the hidden one
veracrypt -t --protect-hidden=yes --pim="$PIM" --keyfiles="$K1,$K2" \
  --protection-pim="$PIM" --protection-keyfiles="$K1,$K2" --filesystem=none "$DEV"
veracrypt -t -l -v                         # Virtual Device: /dev/loopN, Hidden Volume Protected: Yes

# 3) the outer volume's file system — FAT32 (or exFAT: mkfs.exfat -L OUTER), NOT ext4 (explained below); N is the number from "Virtual Device"
mkfs.vfat -F 32 -n OUTER /dev/loopN
mkdir -p /mnt/outer; mount /dev/loopN /mnt/outer                  # ... copy the "decoy" files in ...
umount /mnt/outer; veracrypt -t -u "$DEV"
```

> **Warning**
>
> **With protection there is no block device `/dev/mapper/veracryptN`:** VeraCrypt switches to the FUSE driver, and the virtual device is `/dev/loopN` (see `veracrypt -t -l -v`). **Do not create ext4 on the outer volume (as the first edition advised).** `mkfs.ext4` writes metadata across the whole device (backup superblocks, the journal), reaches the hidden volume area, the protection fires and the write is blocked (`I/O error` in `dmesg`, `mkfs.ext4: Input/output error`), and on unmounting VeraCrypt warns "Data were attempted to be saved to the hidden volume area". The hidden volume stays intact, but the outer file system is not created (according to `veracrypt -t --help` the volume is then switched to read-only mode). FAT32 and exFAT write their metadata at the start of the device — `mkfs.vfat -F 32` and `mkfs.exfat` go through (checked; `mkfs.vfat` is from dosfstools, `mkfs.exfat` from exfatprogs). NTFS was not checked. After that always mount the outer volume with `--protect-hidden=yes`: when data reaches the hidden volume area, VeraCrypt blocks the write (`Hidden Volume Protected: Yes (damage prevented!)`) and the hidden volume is not harmed; otherwise the write overwrites the hidden volume.

## 6. ext4 inside the volume and mounting from the console

### 6.1. The first time: create ext4 inside the volume

```bash
# 1) mount the volume without a file system — the block device /dev/mapper/veracryptN (dm-crypt) appears
read -rsp 'Password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --mount "$DEV" --filesystem=none --pim="$PIM" --keyfiles="$K1,$K2"
unset PASS

veracrypt -t -l                          # you will see: /dev/sdX  /dev/mapper/veracrypt1  -

# 2) create ext4 on the virtual device (substitute the real one from the output above!)
mkfs.ext4 -m 0 -L vault /dev/mapper/veracrypt1

# 3) mount and check
mkdir -p /mnt/vault
mount -o noatime /dev/mapper/veracrypt1 /mnt/vault
echo test > /mnt/vault/.check && cat /mnt/vault/.check && rm /mnt/vault/.check

# 4) unmount (IMPORTANT: the volume is unmounted by the volume path or the mount point)
umount /mnt/vault
veracrypt -t -u "$DEV"                   # or: veracrypt -t -u /mnt/vault
```

> **Note**
>
> **Unmounting: `-u` / `--unmount`.** The `-d` / `--dismount` switch is deprecated in 1.26.x: `veracrypt -t --help` prints "Unmount volume (deprecated: use 'unmount')". It still works for now, but use `-u`. Without an argument `veracrypt -t -u` unmounts all volumes; `-u /mnt/vault` also unmounts the file system, so a separate `umount` before it is not required (checked).

> **Warning**
>
> **A subtlety (checked):** `veracrypt -t -u /dev/mapper/veracrypt1` prints "No such volume is mounted" — you must unmount by the **volume path** (`-u /dev/sdX`) or by the **mount point** (`-u /mnt/vault`).

### 6.2. Everyday use

```bash
# mount in one call (the file system is detected automatically, or give --filesystem=ext4)
# the mount point must already exist: otherwise "mount point does not exist"
# (since 1.26.31 VeraCrypt creates directories only for the default names /media/veracryptN)
mkdir -p /mnt/vault
read -rsp 'Password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --mount "$DEV" /mnt/vault --filesystem=ext4 --pim="$PIM" --keyfiles="$K1,$K2"
unset PASS
# ... work in /mnt/vault ...

# unmount
umount /mnt/vault
veracrypt -t -u "$DEV"

# state
veracrypt -t -l
```

### 6.3. Wrapper scripts

```bash
#!/usr/bin/env bash   # ~/bin/vc-mount.sh
set -euo pipefail
DEV=/dev/sdX; MNT=/mnt/vault; PIM=31
KF=/mnt/usb/keyfile_a.dat,/root/.local/share/keys/keyfile_b.dat
read -rsp 'Password: ' PASS; echo
sudo mkdir -p "$MNT"
printf '%s' "$PASS" | sudo veracrypt -t --stdin --non-interactive \
  --mount "$DEV" "$MNT" --filesystem=ext4 --pim "$PIM" --keyfiles "$KF"
unset PASS; echo "mounted at $MNT"
```

```bash
#!/usr/bin/env bash   # ~/bin/vc-umount.sh
set -euo pipefail
MNT=/mnt/vault; DEV=/dev/sdX
sudo umount "$MNT" 2>/dev/null || true
sudo veracrypt -t --non-interactive -u "$DEV"
echo "volume unmounted"
```

### 6.4. The file system at creation time and mount options (checked on a file container, 1.26.31)

```bash
# the file system can be created right when the volume is created — instead of step 2 of 6.1. These work: ext2, ext3, ext4, FAT
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --create /path/to/vol.hc --size=64M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 \
  --keyfiles= --filesystem=ext4 --random-source=/dev/urandom

# read-only: the file system is mounted ro
veracrypt -t -m ro --mount /path/to/vol.hc /mnt/vault --pim=12 -k ""
# mount(8) options for the file system inside the volume
veracrypt -t --mount /path/to/vol.hc /mnt/vault --pim=12 -k "" --fs-options=noatime,nodev,nosuid
```

Checked: after `-m ro` a write gives "Read-only file system"; `--fs-options` shows up in `findmnt` (`rw,nosuid,nodev,noatime`). For `--filesystem=exfat|ntfs|btrfs` VeraCrypt calls an external `mkfs.*`; if it is missing, creation fails with "mkfs.exfat not found in system directories" (the test image had none of them). The value `xfs` is not accepted ("Unknown option: xfs"). `--filesystem=none` disables creating and mounting a file system.

## 7. TRIM: how to check that it does not reach the SSD

On Linux VeraCrypt (kernel-crypto mode, which is the default) creates the dm-crypt device **without** the `allow_discards` option. So discard/TRIM from the file system inside the volume **does not reach the SSD**: `fstrim` answers "the discard operation is not supported", `lsblk -D /dev/mapper/veracrypt1` shows `DISC-MAX 0B`, and `dmsetup table` has no `allow_discards`. This was checked on 1.26.31 (`manual-verification/logs/`); in the source the table is assembled in `src/Core/Unix/Linux/CoreLinux.cpp` (`dmCreateArgs`) only from the cipher, the key, the offsets and the device — with no optional parameters.

> **Warning**
>
> **A discrepancy with the official documentation.** The "Trim Operation" page says that on Linux VeraCrypt "does not block the trim operation" with kernel crypto and that `-m nokernelcrypto` is needed to block it. On 1.26.31 this was not confirmed: discard does not pass even without `nokernelcrypto`. So do not rely on the documentation or on this manual — check your own build with the commands below. If in your build `dmsetup table` does contain `allow_discards`, consider TRIM enabled. This was not checked on a real SSD: the test ran in a virtual machine.

```bash
# 1) does the disk advertise TRIM at all? (SATA; for NVMe lsblk -D is enough)
hdparm -I /dev/sdX | grep -i trim          # "Data Set Management TRIM supported"
lsblk -D /dev/sdX                          # DISC-GRAN/DISC-MAX (0B — not advertised)
cat /sys/block/sdX/queue/discard_granularity /sys/block/sdX/queue/discard_max_bytes

# 2) is discard passed through the volume?
#    mount the volume (section 6.2), then:
lsblk -D /dev/mapper/veracrypt1            # DISC-MAX 0B → discard does not pass
dmsetup table | grep veracrypt             # the crypt line has no "allow_discards" → it does not pass
fstrim -v /mnt/vault                       # "the discard operation is not supported"
```

> **Note**
>
> **What this means for stealth:** deleted blocks inside the volume are not zeroed on the SSD, the "map" of free and used space does not leak (see section 11 and test T4). Do not add `discard` to the mount options and do not enable `allow_discards` by hand (`dmsetup reload`) — that is exactly how the map of T4 appears. The option `-m nokernelcrypto` is unrelated to TRIM: it switches the volume to the FUSE driver, and there is no block device `/dev/mapper/veracrypt*` in that mode.

## 8. Checking stealth after creation

```bash
# the disk has no partition table, no file system, no signatures:
wipefs /dev/sdX                  # empty
blkid -p /dev/sdX                # nothing
fdisk -l /dev/sdX                # only the "Disk /dev/sdX: …" lines — no "Disklabel type" and no partition list
lsblk -f /dev/sdX                # the FSTYPE column is empty
ls /dev/sdX*                     # only /dev/sdX itself, no /dev/sdX1

# statistics: the whole disk is uniform noise (χ² ≈ 255±23 for a random megabyte)
python3 - <<'EOF'
import collections
d = open('/dev/sdX','rb').read(1048576)          # 1 MiB (or head -c 1M /dev/sdX | ...)
c = collections.Counter(d)
n, k = len(d), 256
chi = sum((v - n/k)**2 for v in c.values()) * k / n
print(f'chi2 = {chi:.1f}   (random data: ~255, structured: thousands and above)')
EOF

# the volume header is random (64-byte salt + 448 encrypted bytes; the VERA magic only after the password)
dd if=/dev/sdX bs=512 count=1 status=none | od -An -tx1 | head -2
```

The live ISO of this repository has no Python. There `vcnvme check DISK` prints the signatures and partitions and the same chi-squared statistic for 1 MiB at the start, in the middle and at the end of the disk (computed with `awk`; noise is about 255, structure gives thousands or more):

```bash
vcnvme check nvme0n1
```

## 9. Maintenance: changing the password, header backup

### 9.1. Changing the password / PIM / keyfiles — interactively only

```bash
# VeraCrypt asks every question itself, one by one; passwords are not echoed
veracrypt -t -C "$DEV" --random-source=/dev/urandom
```

The order of the questions (checked on 1.26.31, `manual-verification/logs/`):

| # | Question | What to enter |
|---|---|---|
| 1 | `Enter password:` | the current password |
| 2 | `Enter current PIM:` | the current PIM (12 for the scheme above) |
| 3 | `Enter keyfile [none]:`, then `[finish]` | **only if the volume could not be opened without keyfiles**: the current keyfiles one by one, an empty line ends the list. If the keyfiles are given on the command line (`--keyfiles=F1,F2`) or the volume has none, this question does not appear |
| 4 | `Enter new password:` and `Re-enter password:` | the new password, twice |
| 5 | `Enter new PIM:` | the new PIM |
| 6 | `Keep current keyfiles? (y=Yes/n=No) [Yes]:` — if the volume has keyfiles; if it has none — straight to `Enter new keyfile [none]:` | Enter = keep the current ones; `n` → the new keyfiles one by one (`Enter new keyfile [none]:`, then `[finish]`), an empty line ends the list |

At the end it prints "Password, PIM and/or keyfile(s) successfully changed". The KDF can be changed at the same time with `--new-hash=…` (for example `--new-hash=SHA-512`; checked). Careful: with `-C` the option `--hash=…` sets the KDF used to open the *current* header (on an Argon2id volume `-C --hash=SHA-512` ended with "Incorrect PRF (hash)"), although the help says the KDF is changed with `--hash`.

> **Warning**
>
> **Do not use the command from the first edition:**
>
> ```bash
> printf '%s\n%s' "$OLD" "$NEW" | veracrypt -t --stdin --non-interactive -C "$DEV" ... --new-keyfiles="$K1,$K2"
> ```
>
> `--stdin` reads only the **first** line of standard input — one password; the "new password" on the second line is lost. VeraCrypt 1.26.31 reports success and in fact sets an **empty password**: the volume opens with the keyfiles alone (`-p ""`), while neither the old nor the "new" password fits. Reproduced on a container: `manual-verification/logs/`, checks "9 BUG reproduced". If you have already changed a password with this command, change it again interactively (the command above) and check that the volume opens with the intended password.

Good to know:

- Only the header (primary and backup) is changed; the master key that encrypts the data stays the same (per the VeraCrypt documentation; not tested in the virtual machine).
- Old header backups still open with the *old* password: delete them and make a new backup (9.2). If the old password may have leaked and someone may have copied the header or a disk image, changing the password is not enough — create a new volume (a new master key) and move the data.
- There is also a non-interactive variant (`--new-password=…`, `--new-pim=…`, `--new-keyfiles=…`), but then the new password is visible in `ps` and in the shell history; it is not recommended for regular use.

### 9.2. Header backup and restore

```bash
# header backup (protects against damage to the first 128 KiB; store it OFF the disk). The command is interactive: it asks for the
# password, PIM, keyfiles (of the outer volume), "does the volume contain a hidden volume" (Enter = no), a confirmation and the backup file name.
# Without --random-source VeraCrypt demands at least 320 randomly typed characters.
veracrypt -t --backup-headers --random-source=/dev/urandom "$DEV"

# restore: 1) from the copy inside the volume (in the last 128 KiB) or 2) from an external file
veracrypt -t --restore-headers "$DEV"

# if the primary header is damaged, the volume can be opened using the embedded copy:
veracrypt -t -m headerbak --mount "$DEV" ...
```

Checked on 1.26.31 (the first 128 KiB of the device zeroed with `dd`): a plain mount fails, a mount with `-m headerbak` works, `--restore-headers` (both variants) brings the volume back to a working state. A restore also brings back the password that was valid when the backup was made.

## 10. Safe-use checklist

- **Password** — only `--stdin`/interactively, not through `-p` (visible in `ps` and in the history).
- **Remember the PIM**: an Argon2id volume will not open without the correct `--pim` (there is no guessing).
- **Keyfiles**: keep a backup; a disk + keyfile on one USB stick = one point of failure/compromise.
- **Do not mount the volume** on machines with an unencrypted system where stealth matters: traces remain in logs (Windows Event 98 with `\Device\VeraCryptVolumeXX`, shellbags and so on; the Linux console version does not write the `History.xml` history, but the file manager/journals do).
- **Memory**: if a running machine is seized, the keys may be in RAM; power the computer off when seizure is a threat.
- **Keep up to date.** What the official release notes ([veracrypt.io](https://veracrypt.io/en/Release%20Notes.html)) say: <br>— 1.26.29 fixed GHSA-jjcr-75w7-58jp / CVE-2026-54073 (listed in the Windows section): a quick format of a hidden volume in a **file container** left plaintext zero sectors every 128 MiB, which could damage plausible deniability. Affected are hidden volumes in file containers created with versions **1.26.6–1.26.28** (a regression of 1.26.6); they must be created again. The first edition of this manual gave the range wrongly ("1.26.6–1.26.24"). The release notes do not say this about hidden volumes on a raw device, as in section 5.4. <br>— 1.26.30 (Linux/macOS/BSD): CVE-2026-77372 (a heap buffer overflow when deserializing requests of the privileged service), leaking of the service's file descriptors into child processes; for Linux/FreeBSD also GHSA-wf3r-pjv3-fcxx (the generic installer; distribution packages and AppImage are not affected); `--stdin` no longer silently accepts an empty password. <br>— 1.26.31: programs launched by VeraCrypt no longer inherit its open files, devices and internal pipes. <br>Use 1.26.31 or newer.
- **A disk pulled out of the computer**: nothing can be done with it without the password/keyfiles — the header and data are indistinguishable from random; the only real threat is password guessing (Argon2id 1 GiB / 13 iterations makes it expensive).

## 11. Ready-made scheme: one SSD — one volume — one ext4 (white noise, no hidden volumes)

The minimal "all in one" configuration: the whole disk is a single VeraCrypt volume on a raw device (no partition table), with one ext4 inside. After a full format **the whole disk reads as uniform white noise**: no MBR/GPT, no file system, no signatures — checked on the test bench (section "Appendix", T3).

```bash
# 0) make sure of the device (by serial number!), see section 3.1
lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN
DEV=/dev/sdX

# 1) preparation: old data out, including hidden NAND blocks (section 3)
umount ${DEV}* 2>/dev/null || true
wipefs -a $DEV
hdparm --user-master u --security-set-pass NULL $DEV         # SATA only; for NVMe — section 3a (nvme sanitize / format)
hdparm --user-master u --security-erase-enhanced NULL $DEV   # if frozen — suspend/resume or hotplug

# 2) the keyfile (keep it OFF the disk!)
veracrypt -t --create-keyfile /mnt/usb/keyfile.dat --random-source=/dev/urandom

# 3) the volume on the whole disk: AES-256-XTS + Argon2id, FULL format (this is the white noise)
read -rsp 'Password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --create $DEV --volume-type=normal \
  --encryption=AES --hash=Argon2id --pim=12 \
  --keyfiles=/mnt/usb/keyfile.dat \
  --filesystem=none --random-source=/dev/urandom
unset PASS

# 4) once: create ext4 inside the volume
#    (we type the password again: after unset PASS in step 3 the variable is empty, and with "$PASS" the volume would not open)
read -rsp 'Password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --mount $DEV --filesystem=none --pim=12 --keyfiles=/mnt/usb/keyfile.dat
unset PASS
mkfs.ext4 -m 0 -L vault /dev/mapper/veracrypt1
veracrypt -t -u $DEV

# 5) everyday use (the mount point must exist)
mkdir -p /mnt/vault
read -rsp 'Password: ' PASS; echo
printf '%s' "$PASS" | veracrypt -t --stdin --non-interactive \
  --mount $DEV /mnt/vault --filesystem=ext4 --pim=12 --keyfiles=/mnt/usb/keyfile.dat
unset PASS
# ... work in /mnt/vault ...
umount /mnt/vault && veracrypt -t -u $DEV

# 6) stealth check (section 8): should be empty and uniform
wipefs $DEV; blkid -p $DEV; fdisk -l $DEV; lsblk -f $DEV
```

### Why this gives deniability and white noise

- A **full format** fills every byte of the disk with random data — entropy χ² ≈ 255, \~0.4% zeros, no "islands" of an old file system (on the test bench: 228–256 in all regions).
- **No partition table and no signatures**: the string "VERA" lies inside the encrypted header, it is not on the disk; `wipefs`/`blkid`/`fdisk` find nothing.
- **Deniability without a hidden volume** = the story "the disk was simply wiped with random data by a utility" — this is a scenario officially recognized by VeraCrypt (see Plausible Deniability). As long as the password is not known, a volume cannot be told apart from a wiped disk.
- **TRIM does not spoil the picture**: in 1.26.31 (as in 1.26.29) on Linux the dm table is created without `allow_discards` (checked: `fstrim` answers "not supported"). Deleted files stay as cipher noise, the disk is not "stained" with zeros. Do not add `discard` to the mount options and do not touch the dm table by hand.

> **Warning**
>
> **Two caveats:**
>
> 1. **Deniability without a hidden volume works as long as nobody demands the password under pressure.** A hidden volume gives a "decoy" password; with a single volume there is one story — "this is a wiped disk". If your threat model does not include coercion, the scheme is sufficient.
> 2. **Do not lose the PIM and the keyfile.** An Argon2id volume with a different PIM will not open (there is no PIM guessing); losing/changing the keyfile = losing the data forever. Keep a backup of the keyfile in a safe place, separate from the disk.

If you want the "maximum" resistance to brute force, use `--pim=31` (1 GiB of Argon2id memory on every mount) instead of `12`.

## Appendix. Lab tests on a virtual "SSD"

All checks were run on a test bench: a virtual SCSI disk `scsi_debug` of 2 GiB (`/dev/sdc`, with UNMAP/TRIM enabled — `modprobe scsi_debug dev_size_mb=2048 lbpu=1 lbprz=1`) and a 1 GiB loop device for the hidden volume test. The official console binary VeraCrypt 1.26.29 was used (tests T1–T5 are the results of the author of the original version of the manual; T3–T5 were partly repeated on 1.26.31 in QEMU (T3: `wipefs`/`blkid`/`fdisk` and the χ² of the first MiB; T4: `fstrim` and `dmsetup table` without a manually added `allow_discards`; T5: the outer and hidden volume passwords, the protection), see `manual-verification/logs/` in the repository; T1–T2 were not repeated). A real ATA SECURITY ERASE is a hardware command of the controller; in the sandbox its effect was emulated by deterministically zeroing all LBAs (`blkdiscard --zeroout`).

### T1. TRIM erases "deleted remnants"

```text
filled the disk: ext4 + files + 4 SECRET_MARKER* markers in the raw device
grep -c SECRET_MARKER /dev/sdc            # → 4  (the data is visible)
blkdiscard /dev/sdc                       # TRIM of the whole disk
grep -c SECRET_MARKER /dev/sdc            # → 0  (zeros were read — the map of free blocks leaked)
```

### T2. Secure Erase (emulation) → a zeroed disk

```bash
blkdiscard --zeroout /dev/sdc             # an analogue of the effect of ATA Secure Erase
# result: the first 8 MiB are all zeros; 0 markers
```

### T3. A VeraCrypt volume on a raw device (AES + Argon2id, full format)

```bash
veracrypt -t --stdin --non-interactive -c /dev/sdc --volume-type=normal \
  --encryption=AES --hash=Argon2id --pim=12 -k keyfile.dat \
  --filesystem=none --random-source=/dev/urandom
```

| Check | Result |
|---|---|
| `wipefs / blkid / fdisk / lsblk -f` | empty — no partition table, no file system, no metadata |
| `grep` "VERA", "TrueCrypt", markers | 0 matches (the magic is inside the encrypted header) |
| entropy χ² (start/data/middle/end) | 228–256 against a random reference of ≈255 — uniform noise over the whole disk |
| contrast: plain ext4 | χ² = 2.66×10⁸ — the file system structure is visible at once |

### T4. TRIM through the volume: effectively blocked on Linux in 1.26.29–1.26.31

```bash
fstrim -v /mnt/vault     # → "the discard operation is not supported"
```

The reason — in the source `Core/Unix/Linux/CoreLinux.cpp` the dm-crypt table is created **without `allow_discards`** (re-checked on 1.26.31: `dmsetup table`). For illustration the option was added by hand in the test (`dmsetup reload … 1 allow_discards`): after that `fstrim` zeroed the free blocks, and a readable "map" appeared on the raw disk: the first \~18 blocks of 64K are random (the superblock and files), then solid zeros. Conclusion: with the default settings there is no leak; if discard is passed through by hand, deniability suffers exactly this way.

### T5. A hidden volume: deniability and uniformity

```text
outer volume 1 GiB (full format, no file system) → hidden 400 MiB inside →
into the hidden one: top_secret.txt; into the outer one: report.docx, vacation.jpg, movie.mkv
```

| Check | Result |
|---|---|
| the outer volume password | sees only harmless files (movie.mkv, report.docx, vacation.jpg) |
| the hidden volume password | sees top\_secret.txt — the data is intact after writing to the outer volume |
| entropy in the hidden header slot (64K) and at the boundary of the hidden data | χ² ≈ 220–268, \~0.4% zeros — there is no statistical boundary, the hidden volume is indistinguishable |
| `grep` "TOP\_SECRET", passwords | 0 matches on the raw device |
| a false positive | the string "VERA" happened to occur once in 2 GiB of noise (expected: \~1 per 4 GiB) — a single match proves nothing |

> **Note**
>
> **A side observation:** when mounting with hidden volume protection (`--protect-hidden=yes`) VeraCrypt on Linux switches to the FUSE driver (in the source: `HiddenVolumeReadOnly → NotApplicable` for kernel crypto) — there is no block device `/dev/mapper/veracrypt*` in this mode, the virtual device is `/dev/loopN`. **Clarification 2026-12:** the first edition said here "ext4 is created inside by an ordinary mount of the outer volume without protection" — this is dangerous (mkfs writes metadata into the hidden volume area too) and unnecessary: on the repeat run (1.26.31) the outer volume's file system is created under protection, but it must be FAT32, not ext4 — see section 5.5. Also VeraCrypt detaches the loop device when a file container is unmounted — reattach `losetup` after every `-u`.

## Sources

- Source of 1.26.31: [github.com/veracrypt/VeraCrypt](https://github.com/veracrypt/VeraCrypt/tree/VeraCrypt_1.26.31) (Volume/VolumeHeader.cpp, Volume/VolumeLayout.cpp, Core/VolumeCreator.cpp, Driver/Ntdriver.c, Common/Pkcs5.c — get\_argon2\_params, Build/Packaging/arch/)
- Release and binaries: [VeraCrypt 1.26.31 Releases](https://github.com/veracrypt/VeraCrypt/releases/tag/VeraCrypt_1.26.31), [Release Notes](https://veracrypt.io/en/Release%20Notes.html)
- Documentation: [Argon2id](https://veracrypt.io/en/Argon2id.html), [Trim Operation](https://veracrypt.io/en/Trim%20Operation.html), [Plausible Deniability](https://veracrypt.io/en/Plausible%20Deniability.html), [Volume Format Specification](https://veracrypt.io/en/VeraCrypt%20Volume%20Format%20Specification.html), [Linux Build Guide](https://veracrypt.io/en/CompilingGuidelineLinux.html)
- Arch: [the veracrypt package in extra](https://archlinux.org/packages/extra/x86_64/veracrypt/)
- SU650: [Hardware Corner — ADATA SU650](https://www.hardware-corner.net/ssd-database/ADATA-SU650-SU655/), [TechPowerUp SU650](https://www.techpowerup.com/ssd-specs/adata-ultimate-su650-480-gb.d1002)

Corrected edition: a review of the 1.26.31 source and a run of the commands on the official console binary VeraCrypt 1.26.31 in QEMU (creating an Argon2id volume, mounting through dm-crypt, mkfs.ext4 on /dev/mapper/veracrypt\*, unmounting, changing the password, header backup, hidden volume). The list of corrections is in [manual-verification/CHANGES.md](manual-verification/CHANGES.md).

## Donate

Support this project with Monero (XMR):

```
4BEb8AUfSwQbGaHSVnBn2sMkFsYvrA6Eq4UyEf3JtcEZJd9eSm96YiZZwMWunKq6fUZSuAomwY4P835ybppBxi3NRY2ncMY
```

## License

- Code (everything under [tools/](tools/), [iso/](iso/) and the test harness in [manual-verification/](manual-verification/)): MIT, see [LICENSE](LICENSE).
- The manual text (this README, [manual-verification/README.md](manual-verification/README.md), [manual-verification/CHANGES.md](manual-verification/CHANGES.md)): Creative Commons Attribution 4.0 International (CC BY 4.0), see [LICENSE-CC-BY-4.0](LICENSE-CC-BY-4.0).
- The ISO contains software under many other licences (Debian packages: see `/usr/share/doc/*/copyright` on the image; VeraCrypt: Apache-2.0 / TrueCrypt License 3.0).
