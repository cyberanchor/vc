# NVMe SSD -> one VeraCrypt volume over the whole disk

English translation of the author's working notes, adapted from section 11 of the
VeraCrypt manual (`veracrypt_manual.html`) for NVMe. The manual targets a SATA disk:
its `hdparm --security-*` commands **do not apply to NVMe**. NVMe has its own erase
commands: `nvme sanitize` and `nvme format`. Errors of the manual are corrected here
(see the end of the file).

All commands run as root. Steps 3, 4 and 5 **destroy data irreversibly** on the chosen
disk. On the VCNVME Live ISO everything below is preinstalled and `vcnvme` automates
most of it (`vcnvme --help`); this guide explains what happens underneath.
The live ISO has no Python: use `vcnvme check DISK` instead of the Python snippet of step 9.

## 0. Packages (Arch Linux host; not needed on the live ISO)

```sh
pacman -S --needed nvme-cli fuse2 device-mapper util-linux e2fsprogs python
# if the system was not updated for a long time (gcc-libs instead of libgcc) and you do not want to update it:
# pacman -U https://archive.archlinux.org/packages/l/libnvme/libnvme-1.16.1-2-x86_64.pkg.tar.zst \
#           https://archive.archlinux.org/packages/n/nvme-cli/nvme-cli-2.16-1-x86_64.pkg.tar.zst
./vc-console-install.sh               # console VeraCrypt 1.26.31 -> /usr/local/bin/veracrypt
veracrypt --text --version            # VeraCrypt 1.26.31
```

## 1. Find the right disk (twice, by serial number)

```sh
nvme list                                   # Node, SN, Model, size
lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
ls -l /dev/disk/by-id/ | grep nvme-         # model_serial -> nvmeXn1
findmnt -rno SOURCE / ; swapon --show       # system disk and swap: do not touch!
```

Set variables (X is the number of the **new** disk; the system disk is often nvme0):

```sh
CTRL=/dev/nvmeX          # controller (character device): for sanitize, id-ctrl
DEV=/dev/nvmeXn1         # namespace (block device): for format and VeraCrypt
lsblk -o NAME,SIZE,MODEL,SERIAL "$DEV"      # check model and serial once more
```

nvmeX numbers can change between boots: check them with `nvme list` before every session.

## 2. What the disk can do

```sh
nvme id-ctrl -H "$CTRL" | grep -A4 -iE '^sanicap|^fna'
#  sanicap [0:0] Crypto Erase Sanitize Supported      -> --sanact=4 possible
#          [1:1] Block Erase Sanitize Supported       -> --sanact=2 possible
#          [2:2] Overwrite Sanitize Supported         -> --sanact=3 possible (slow, wears NAND)
#  fna     [2:2] Crypto Erase Supported as part of Secure Erase -> format --ses=2 possible
nvme list-ns "$CTRL"                                # there should be one namespace
nvme id-ns -H "$DEV" | grep -E 'LBA Format|in use'  # sector sizes; "in use" = current
nvme id-ns -H "$DEV" | grep -A3 -i dlfeat           # what is read back after erase (zeros or not)
lsblk -D "$DEV"                                     # TRIM: DISC-MAX != 0B
```

## 3. Remove old signatures

```sh
umount "$DEV"* 2>/dev/null || true
wipefs -a "$DEV"p* 2>/dev/null || true    # partition signatures (if any)
wipefs -a "$DEV"                          # partition table and whole-disk signatures
```

## 4. Hardware erase (choose ONE variant)

**A. Sanitize - the best variant.** Erases the whole controller, including the spare area
(overprovisioning) and caches. If power is lost, the erase continues after power-on.

```sh
nvme sanitize "$CTRL" --sanact=2        # Block Erase: physically erases NAND blocks (preferred)
#   or, if Block Erase is not supported:
nvme sanitize "$CTRL" --sanact=4        # Crypto Erase: changes the drive's internal key

watch -n 2 "nvme sanitize-log $CTRL"    # wait for: SPROG 65535 and SSTAT "completed successfully"
```

Do not power off or suspend the machine while sanitize runs. The disk answers with errors
meanwhile; this is normal.

**B. If sanitize is not supported - format with Secure Erase:**

```sh
LBAF=$(nvme id-ns -H "$DEV" | sed -n 's/^LBA Format *\([0-9]*\).*in use.*/\1/p')   # current format
echo "LBAF=$LBAF"                       # must be a number (usually 0)
nvme format "$DEV" --lbaf="$LBAF" --ses=1   # User Data Erase
#   or (if fna [2:2] = 1):
nvme format "$DEV" --lbaf="$LBAF" --ses=2   # Cryptographic Erase
```

Optionally switch to 4 KiB sectors if they appear in the `LBA Format` list:
`nvme format "$DEV" --lbaf=N --ses=1`. VeraCrypt supports 512- and 4096-byte sectors.

**C. The disk supports neither A nor B:** `blkdiscard -f "$DEV"`. The full VeraCrypt
format (step 6) then overwrites the whole capacity.

**Check:**

```sh
nvme ns-rescan "$CTRL"
dd if="$DEV" bs=1M count=8 status=none | od -An -tx1 -v | sort | uniq -c | sort -rn | head -3
lsblk -f "$DEV"; ls "$DEV"*             # no filesystem, no partitions nvmeXn1pY
```

After Block Erase or format you normally read zeros (or FF, see DLFEAT). After Crypto Erase
random bytes may be read; that is normal too.

## 5. Keyfile (not on this disk!)

```sh
K=/mnt/usb/keyfile.dat
veracrypt -t --create-keyfile "$K" --random-source=/dev/urandom
chmod 600 "$K"; sha256sum "$K"          # back it up: losing the keyfile = losing the data
```

## 6. Volume over the whole disk: AES-256-XTS + Argon2id, FULL format

```sh
read -rsp 'New password: ' PASS; echo
printf '%s\n' "$PASS" | veracrypt -t --non-interactive --stdin \
  --create "$DEV" --volume-type=normal \
  --encryption=AES --hash=Argon2id --pim=12 \
  --keyfiles="$K" --filesystem=none --random-source=/dev/urandom
unset PASS
```

- Without `--quick` the whole disk is filled with random data ("white noise"). On NVMe this
  takes minutes to hours. Run it in tmux.
- The disk must have no partitions, otherwise VeraCrypt refuses (DEVICE_PARTITIONS_ERR):
  that is what step 3 is for.
- `--pim=12` gives Argon2id 416 MiB / 6 iterations; `--pim=31` gives 1 GiB / 13 iterations
  (maximum memory). Remember the PIM: it is not searched for when mounting.

## 7. First time: ext4 inside the volume

```sh
read -rsp 'Password: ' PASS; echo       # <- the manual skips this step (PASS was already unset)
printf '%s\n' "$PASS" | veracrypt -t --non-interactive --stdin \
  --mount "$DEV" --filesystem=none --pim=12 --keyfiles="$K"
unset PASS
veracrypt -t -l                         # find the name: /dev/mapper/veracryptN
mkfs.ext4 -m 0 -L vault /dev/mapper/veracrypt1     # N from the output above
veracrypt -t -u "$DEV"
```

## 8. Everyday use

```sh
mkdir -p /mnt/vault
read -rsp 'Password: ' PASS; echo
printf '%s\n' "$PASS" | veracrypt -t --non-interactive --stdin \
  --mount "$DEV" /mnt/vault --filesystem=ext4 --pim=12 --keyfiles="$K"
unset PASS
# ... work ...
veracrypt -t -u /mnt/vault              # unmount by mount point or by "$DEV"
```

`-u /dev/mapper/veracryptN` does not work: unmount by the volume path or the mount point.

## 8a. Change password / PIM / keyfiles

Interactive only: VeraCrypt asks for everything in turn and prints no passwords.

```sh
veracrypt -t -C "$DEV" --random-source=/dev/urandom
#  Enter password:            <- current password
#  Enter current PIM:         <- current PIM (Enter = default; 12 for the scheme above)
#  Enter keyfile [none]:      <- /mnt/usb/keyfile.dat, then an empty Enter
#  Enter new password:        <- new password (twice)
#  Enter new PIM:             <- new PIM
#  Keep current keyfiles?     <- y
```

**Do NOT use** the command from section 9 of the manual
(`printf '%s\n%s' "$OLD" "$NEW" | veracrypt --stdin --non-interactive -C ... --new-keyfiles=...`):
`--stdin` reads only the first line and the new password is lost. VeraCrypt 1.26.31 says
"successfully changed" but actually sets an **empty password**: the volume then opens with
the keyfiles alone, and neither the old nor the new password works. Verified on a test
container on 2026-12-15.

More on changing the password:
- Only the header changes (primary and backup at the end of the disk); it takes seconds.
  The master key that encrypts the data stays the same.
- Old header backups (`--backup-headers`) still open with the old password. Delete them and
  make a new backup.
- If the old password may have leaked and someone may have copied the header or a disk image,
  changing the password is not enough: create a new volume (new master key) and move the data.

## 9. Stealth check

```sh
wipefs "$DEV"; blkid -p "$DEV"; fdisk -l "$DEV"; lsblk -f "$DEV"     # empty
vcnvme check nvme0n1       # chi-squared per MiB at start/middle/end: noise is about 255, structure is thousands
```

(The original used a Python snippet computing the same statistic; `vcnvme check` does it in awk.)

## TRIM

In 1.26.31 (as in 1.26.29) the dm-crypt table is created **without** `allow_discards`: there is
not a single mention of discard in `src/Core/Unix/Linux/`. So TRIM from inside the volume does
not reach the SSD and the map of used space does not leak. Do not add `discard` to the mount
options and do not edit the dm table by hand. Section 7 of the manual ("TRIM may reach the SSD")
contradicts this and is wrong; the correct conclusion is in its section 11 and test T4.

## What was corrected compared with the manual

1. SATA commands `hdparm --security-*` replaced by NVMe: `nvme sanitize` / `nvme format --ses`.
2. Section 11, step 4: after `unset PASS` the password was not entered again but `$PASS` was used
   (an empty password would be substituted). Here the password is entered again.
3. Section 5.4 (hidden volume): the comment `# size of the hidden volume` stands before `\`, which
   breaks the command. A hidden volume is not used in this scheme.
4. Section 1.4: `make NOGUI=1` without wxWidgets does not build (the Makefile calls `wx-config`).
   We do not need it: the official binary is installed by a script.
5. Section 9 (changing the password via `--stdin` with two lines) silently sets an empty password, see 8a.
6. Version 1.26.29 -> 1.26.31: fixes vulnerabilities of the privileged service
   (CVE-2026-77372) and of the generic installer (GHSA-wf3r-pjv3-fcxx). The installer script
   is not run at all.

## NVMe through a USB adapter (the disk shows up as /dev/sdX)

A USB-to-NVMe bridge (JMicron JMS583, Realtek RTL9210, ASMedia ASM236x) does not pass
`nvme sanitize` and `nvme format`, and `hdparm --security-*` does not apply to NVMe.

- **The disk is new, there was no data on it:** hardware erase is not needed. The full
  VeraCrypt format (step 6) with `DEV=/dev/sdX` is enough: it overwrites the whole capacity
  with random data. Optionally run `blkdiscard -f /dev/sdX` first if `lsblk -D` shows a
  DISC-MAX other than 0B.
- **The disk held data before:** put it directly into an M.2 slot (or a Thunderbolt enclosure,
  where it appears as /dev/nvmeX), do step 4 (sanitize), then it can go back into the adapter.
- Do not change the LBA format (`nvme format --lbaf`) after creating the volume and write down
  the sector size: `blockdev --getss /dev/sdX`.
- A full format over USB is slow. Plug the laptop into mains power, connect the adapter straight
  into a USB 3 port (no hub) and watch the temperature. If the adapter drops out in the middle
  of the format, create the volume again.

smartctl and temperature check:

    smartctl -a /dev/sdX            # if "Unknown USB bridge": -d sntrealtek | -d sntjmicron | -d sntasmedia
    watch -n 10 "smartctl -A /dev/sdX | grep -i temp"
