# Known issues and limitations

(Entries are added as defects are found and cannot be fixed; see TESTING.md for test-specific limitations.)

- The forensic mode is a software write blocker (see SAFETY.md section 2).
- Secure erase of NVMe inside QEMU: the emulated NVMe has no sanitize support (sanicap 0); only `nvme format --ses=1` was tested.
  Real hardware sanitize paths are unverified on this ISO.
- BitLocker: `cryptsetup` support is present but could not be tested with a real BitLocker image (none available); `dislocker` is not on the ISO.
- **python3 stub**: xfsprogs hard-depends on `python3` and `python3-dbus` (only for `xfs_scrub_all`, which is deleted).
  To keep Python off the image the build purges all Python packages with `dpkg --purge --force-depends` and installs an
  empty package named `python3` (version `0.0.0~vcnvme-stub`, `Multi-Arch: allowed` because xfsprogs depends on `python3:any`) that `Provides: python3-dbus`, so dpkg/apt stay consistent.
  Cost avoided: python3.13 + libpython + python3-dbus (about 30 MiB installed). Side effect: the `.packages` manifest lists `python3 0.0.0~vcnvme-stub`, and
  `xfs_scrub` (online scrub, needs libicu, useless for recovery) is removed.
