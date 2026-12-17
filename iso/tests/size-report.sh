#!/bin/bash
# Size report of an ISO (runs in the test container). usage: size-report.sh ISO WORKDIR
set -euo pipefail
iso=$1; w=$2; mkdir -p "$w/sz"; cd "$w/sz"
echo "ISO:        $(stat -c %s "$iso") bytes = $(( $(stat -c %s "$iso") / 1048576 )) MiB"
xorriso -osirrox on -indev "$iso" -extract /live /w/sz/live >/dev/null 2>&1
for f in live/filesystem.squashfs live/initrd.img live/vmlinuz; do b=$(stat -c %s "$f"); printf '%-26s %10d bytes = %d.%d MiB\n' "$f" "$b" $((b / 1048576)) $((b % 1048576 * 10 / 1048576)); done
file live/initrd.img 2>/dev/null | head -1 || true
unsquashfs -s live/filesystem.squashfs | grep -E 'Compression|Block size|Filesystem size|Number of inodes' || true
rm -rf sq; unsquashfs -d sq -f live/filesystem.squashfs var/lib/dpkg/status boot usr/lib/modules >/dev/null 2>&1 || true
echo "kernel/initrd inside the squashfs /boot: $(find sq/boot -mindepth 1 -maxdepth 1 2>/dev/null | wc -l) files (0 expected: config/rootfs/excludes)"
echo "kernel modules (uncompressed tree): $(du -sm sq/usr/lib/modules 2>/dev/null | cut -f1) MiB"
echo "installed packages: $(grep -c '^Package:' sq/var/lib/dpkg/status) (dpkg status), manifest lines: $(wc -l < live/filesystem.packages)"
echo "20 largest packages by Installed-Size (KiB):"
python3 -I - <<'PY'
import re
pk = open('/w/sz/sq/var/lib/dpkg/status').read().split('\n\n')
rows = []
for p in pk:
    n = re.search(r'^Package: (.+)$', p, re.M); s = re.search(r'^Installed-Size: (\d+)', p, re.M); st = re.search(r'^Status: .* installed', p, re.M)
    if n and s and st: rows.append((int(s.group(1)), n.group(1)))
rows.sort(reverse=True)
tot = sum(r[0] for r in rows)
for s, n in rows[:20]: print('%8d  %s' % (s, n))
print('sum of Installed-Size of all packages: %d KiB = %d MiB (%d packages with a size)' % (tot, tot // 1024, len(rows)))
PY
