# Changelog

## 1.0.0 (unreleased)

- First release: minimal Debian 13 live ISO for disk recovery, audit, secure erase and VeraCrypt.
- Helper scripts (now in `tools/`): `vcnvme` 1.2.0, `diskaudit`, `sdinfo`, `disk-rw`, `rescue-help` and `install-veracrypt-arch.sh` 1.1.0 (see below).
- Boot menu with default / toram / forensic, root autologin, no network, do-no-harm configuration.
- Test suite (QEMU/KVM, pexpect over serial) with raw logs.
- Kernel module stripping keeps `drm.ko`, so `i2c-hid` (laptop touchpads/keyboards) loads; the build fails if a kept storage/input/filesystem module loses a dependency.
- `diskaudit`: `nvme get-log` removed from the read-only allow-list, `-o` on the audited disk is refused, `get-feature 0x05` gets the namespace ID.
- Tests: real module load check, new diskaudit checks with a negative control; results for the rebuilt ISO (sha256 `8c293a6b...`) in docs/TESTING.md.
- Repository restructured: helper scripts in `tools/` (one source of truth, `iso/build.sh` copies them into the image), the ISO sources, docs and tests in `iso/`,
  the VeraCrypt manual as the root `README.md`, its verification in `manual-verification/`.
- Tool versions: `vcnvme` 1.1.0 -> **1.2.0**; `diskaudit`, `sdinfo`, `disk-rw`, `rescue-help` 1.0.0 -> **1.1.0**; `tools/install-veracrypt-arch.sh` (was `extras/arch/vc-console-install.sh`, unversioned) **1.1.0**.
  All six were refactored to one structure (header with exit codes, `usage()` from a heredoc, `-h/--help` and `--version`, one `die()`/`warn()` style `NAME: message`,
  `local` variables, `main()`), shellcheck 0.9.0 and 0.10.0 clean at `-S style`. Behaviour is unchanged except for these deliberate differences:
  the error prefix of `vcnvme` is `vcnvme:` instead of `Error:`; usage errors go to stderr; `sdinfo` reports "no /dev/mmcblk* device" as an error message on stderr;
  `rescue-help` rejects an unknown option or category (exit 1) instead of printing an empty list (own fix commit);
  `install-veracrypt-arch.sh --uninstall` reads `/proc/mounts` instead of `mount | grep -q` and recommends `veracrypt -t -u` (own fix commit).
- `iso/build.sh`, `iso/tests/run-tests.sh` and `fetch-verify-veracrypt.sh` resolve relative paths against the caller's directory (own fix commit).
- The image no longer ships `nvme-secure-format.md`; it ships the manual as `/usr/share/vcnvme-live/veracrypt-manual.md`.
- Tests: the Python helpers (`qlib.py`, `vct.py` and the copies in the test files) are merged into `iso/tests/lib/vmtest.py`; `iso/tests/lint.sh` is the single script list for the CI workflow.
