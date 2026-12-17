# Patches

Only one thing is patched, and only inside the initramfs image of the ISO (nothing in the Debian packages is modified on disk).

## live-boot-media-only.sed

`live-boot` (find_livefs in `/lib/live/boot/9990-misc-helpers.sh`) first tries the medium named by `live-media=`.
If that fails it **falls through to scanning every block device** and mounts each candidate (iso9660, vfat, ext4, ...).
Mounting ext4 read-only with a dirty journal replays the journal, which writes to the disk.
`live-media-timeout=N` does not help: it suppresses the scan but also the check of the named device (the timeout test is the
first statement of `find_livefs`), so the boot simply never finds its medium. Observed with N=3600 in the first build
(`BOOT FAILED! Unable to find a medium containing a live file system`).

The sed script inserts `if [ -n "${LIVE_MEDIA}" ]; then return 1; fi` in front of the scan. The initramfs hook
`/etc/initramfs-tools/hooks/zz-vcnvme` applies it to the copy inside the initrd every time the initramfs is built and
**fails the build** when the file changed upstream so that the script no longer matches (it greps for the inserted text).
