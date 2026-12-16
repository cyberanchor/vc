# Changelog

## 1.0.0 (unreleased)

- First release: minimal Debian 13 live ISO for disk recovery, audit, secure erase and VeraCrypt.
- `vcnvme` 1.1.0 (the 1.0.1 script with English messages, read-only refusal, fixed `--help`), `diskaudit`, `sdinfo`,
  `disk-rw`, `rescue-help`.
- Boot menu with default / toram / forensic, root autologin, no network, do-no-harm configuration.
- Test suite (QEMU/KVM, pexpect over serial) with raw logs.
