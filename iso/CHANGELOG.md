# Changelog

## 1.0.0 (unreleased)

- First release: minimal Debian 13 live ISO for disk recovery, audit, secure erase and VeraCrypt.
- `vcnvme` 1.1.0 (the 1.0.1 script with English messages, read-only refusal, fixed `--help`), `diskaudit`, `sdinfo`,
  `disk-rw`, `rescue-help`.
- Boot menu with default / toram / forensic, root autologin, no network, do-no-harm configuration.
- Test suite (QEMU/KVM, pexpect over serial) with raw logs.
- Kernel module stripping keeps `drm.ko`, so `i2c-hid` (laptop touchpads/keyboards) loads; the build fails if a kept storage/input/filesystem module loses a dependency.
- `diskaudit`: `nvme get-log` removed from the read-only allow-list, `-o` on the audited disk is refused, `get-feature 0x05` gets the namespace ID.
- Tests: real module load check, new diskaudit checks with a negative control; results for the rebuilt ISO (sha256 `8c293a6b...`) in docs/TESTING.md.
