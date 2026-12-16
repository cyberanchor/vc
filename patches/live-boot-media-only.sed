# live-boot (1:20250815~deb13u1), /lib/live/boot/9990-misc-helpers.sh, function find_livefs.
# When the command line names a medium (live-media=...) and that device does not (yet) hold a live
# filesystem, stock live-boot falls through to "scan all block devices": it mounts every candidate, and a
# read-only mount of ext4 replays a dirty journal (a write). With this patch it returns 1 instead
# (the caller retries once per second for 60 s, then panics) and never touches any other device.
/^[[:space:]]*# or do the scan of block devices[[:space:]]*$/i\
\	# vcnvme-live patch: a medium was named on the command line - never fall back to scanning other disks\
\	if [ -n "${LIVE_MEDIA}" ]\
\	then\
\		return 1\
\	fi\

