#!/usr/bin/env python3
"""Prove that the initrd on the ISO contains the patched live-boot (no fall-back scan) and the forensic udev rule.
usage: check-initrd-patch.py INITRD"""
import sys, lzma, re
data = open(sys.argv[1], 'rb').read()
magic = b'\xfd7zXZ\x00'
off = [m.start() for m in re.finditer(re.escape(magic), data)]
print('xz streams at offsets:', off[:5])
ok = {}; info = {}
for o in off:
    try:
        raw = lzma.LZMADecompressor(format=lzma.FORMAT_XZ).decompress(data[o:])
    except Exception as e:
        continue
    if len(raw) < (8 << 20): continue          # modules inside the initrd are xz files too: only the main cpio archive is wanted
    print('main archive: xz stream at %d, %d bytes uncompressed, magic %s' % (o, len(raw), raw[:6]))
    ok['patch'] = b'vcnvme-live patch: a medium was named on the command line' in raw
    i = raw.find(b'vcnvme-live patch')
    if i >= 0:
        print('--- patched find_livefs fragment ---'); print(raw[i - 60:i + 260].decode(errors='replace'))
    ok['rule'] = b'blockdev --setro $devnode' in raw
    ok['blockdev'] = b'usr/sbin/blockdev' in raw or b'sbin/blockdev' in raw
    ok['no-lvm-rule'] = b'69-dm-lvm.rules' not in raw
    ok['no-md-rule'] = b'64-md-raid-assembly.rules' not in raw
    info['initrd-mdadm.conf-has-AUTO--all'] = b'AUTO -all' in raw
    i = raw.find(b'etc/mdadm/mdadm.conf')
    info['initrd-has-mdadm.conf-entry'] = i >= 0
print('required:', ok)
print('informational:', info, '(the initrd has no incremental-assembly udev rule at all, which is what matters; see the md checks of the hash test)')
sys.exit(0 if ok and all(ok.values()) else 1)
