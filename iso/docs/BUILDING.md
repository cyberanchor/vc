# Building

    iso/build.sh [--engine podman|docker] [--out DIR] [--keep-work] [--no-fetch]    # from any directory; a relative --out is relative to the current directory

Requirements: Linux, podman or docker, ~6 GiB free disk space, internet access. Rootless podman works (the build
container is started with `--privileged`, which gives it the capabilities for debootstrap/chroot/mount inside its own user namespace);
with docker the daemon must allow privileged containers. The host stays clean.

What happens:

1. `live-build/Containerfile` is built into the image `vcnvme-live-lb` (debian:trixie + live-build, debootstrap, xorriso,
   squashfs-tools, mtools, dosfstools, gnupg, curl). Override the tag with `VCNVME_LB_IMAGE`.
2. `tools/vcnvme`, `diskaudit`, `sdinfo`, `rescue-help`, `disk-rw` (our scripts, `../tools/` relative to `iso/`) and the manual `README.md` (as `veracrypt-manual.md`) are copied into `config/includes.chroot_after_packages`
   of a work directory (`out/work`), together with `live-build/auto` and `live-build/config`.
3. `scripts/fetch-verify-veracrypt.sh` downloads the official VeraCrypt 1.26.31 console `.deb` for Debian 13 and:
   verifies the detached signatures of the `.deb` and of the published sha256 list against the VeraCrypt key
   `5069A233D55A0EEB174A5FC3821ACD02680D16DE` (the VALIDSIG primary key must be exactly this fingerprint), then
   compares the sha256. The file is renamed to `*_amd64.deb` (live-build silently ignores local packages that do not
   end in `_amd64.deb`/`_all.deb`). A chroot hook fails the build unless `veracrypt --text --version` prints `VeraCrypt 1.26.31`.
4. `lb config` (from `auto/config`) and `lb build` run in the privileged container.
5. The ISO, a `.sha256` file, the package manifest (`.packages`) and the build log are copied to `out/`.

## Design notes

- `--apt-recommends false` and `--debootstrap-options "--variant=minbase"`: everything is listed in
  `config/package-lists/vcnvme.list.chroot`; there is no `live-config`, no `user-setup`, no `locales`, no `python3`
  (xfsprogs hard-depends on python3; the hook `9500-final-strip` purges it, see KNOWN-ISSUES.md).
- Hooks (`config/hooks/normal`): `0100` VeraCrypt assertion, `0200` account/console/timezone/unit masking,
  `0300` kernel module stripping + `depmod` + initramfs (xz) regeneration, `9500` (after live-build's own hooks) python purge + stub, docs/man/locale/hwdb/apt cleanup, mdadm.conf restore.
- The kernel and initrd are also copied to `/boot` inside the squashfs; `config/rootfs/excludes` removes them from the
  squashfs (live-boot uses the copies in `/live` on the medium). `lb binary_rootfs` runs before `binary_linux-image`,
  which copies from `chroot/boot`, so excluding them from the squashfs does not affect the `/live` copies.
- `patches/live-boot-media-only.sed` is applied by an initramfs hook (see patches/README.md).
- Boot menus are fully replaced in `config/bootloaders` (grub-pc/grub.cfg for UEFI and BIOS GRUB, isolinux for BIOS).
- Secure Boot: live-build uses Debian's signed shim and `grub-efi-amd64-signed`; no keys of ours are involved.
- Not reproducible bit-for-bit (timestamps, package updates between builds); `.packages` records what was installed.

## Lint

    iso/tests/lint.sh          # shellcheck -S style + bash -n on all scripts, in a container (Debian trixie, shellcheck 0.10.x)
    LINT_IMAGE=docker.io/library/ubuntu:24.04 iso/tests/lint.sh   # shellcheck 0.9.x, as on the GitHub runner
    iso/tests/lint.sh --local  # the shellcheck of this host (what the GitHub workflow runs)
