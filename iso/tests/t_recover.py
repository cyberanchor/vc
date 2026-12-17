#!/usr/bin/env python3
"""Recovery scenarios (4a-4i). usage: t_recover.py LOG SCENARIO [SCENARIO...]   SCENARIO in a b c d e f g h i
Each scenario is a guest-side script (tests/guest/recover_X.sh) printing 'RESULT name PASS|FAIL detail' lines."""
import sys, os, re, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
log = sys.argv[1]; scen = sys.argv[2:]
W = '/w'; D = W + '/' + os.environ.get('RDIR', 'rdisks'); os.makedirs(D, exist_ok=True)
virt = [('NTFSREC0001', 128), ('EXT4REC0001', 128), ('GPTLOSS0001', 192), ('MBRLOSS0001', 192), ('BADSRC00001', 128),
        ('FSTEST000001', 512), ('FSTEST000002', 128), ('FSTEST000003', 128), ('NWIPE0000001', 32), ('F3PROBE00001', 64), ('F3FS0000001', 64)]
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()
a = qlib.base(mem=3072) + qlib.direct(W + '/vmlinuz', W + '/initrd.img', open(W + '/cmdline.default').read().strip() + ' console=ttyS0,115200') \
    + qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True)
for ser, mb in virt:
    p = '%s/%s.img' % (D, ser); os.system('rm -f %s; truncate -s %dM %s' % (p, mb, p)); a += qlib.virtio(p, ser, ser)
for n, mb in (('sd', 64), ('sata', 64), ('nvme', 64)):
    os.system('rm -f %s/%s.img; truncate -s %dM %s/%s.img' % (D, n, mb, D, n))
a += qlib.sdcard(D + '/sd.img', 'sd0') + qlib.ahci() + qlib.sata(D + '/sata.img', 'sata0', 'SATADISK0001', 0) + qlib.nvme(D + '/nvme.img', 'nv0', 'NVMEDISK001')
a += qlib.virtio(W + '/inject.tar', 'inj', 'INJECT01', ro=True)
ro_hash = {n: sha('%s/%s.img' % (D, n)) for n in ('sata', 'nvme')} if 'i' in scen else {}
g = vct.Guest(a, log); g.wait_shell(900)
g.run("inj=$(lsblk -dno NAME,SERIAL | awk '$2==\"INJECT01\"{print $1}'); mkdir -p /root/t; tar -xf /dev/$inj -C /root/t; ls /root/t /root/t/payload")
for s in scen:
    g.note('=== scenario %s ===' % s)
    out = g.run('bash /root/t/recover_%s.sh 2>&1' % s, 1500)
    for m in re.finditer(r'^RESULT (\S+) (PASS|FAIL|NOTTESTABLE)[ \t]*([^\r\n]*)', out, re.M):
        g.check('%s:%s' % (s, m.group(1)), m.group(2) == 'PASS', m.group(3).strip()[:300])
    if not re.search(r'^RESULT ', out, re.M): g.check('%s:no-result-lines' % s, False)
g.close()
if ro_hash:
    after = {n: sha('%s/%s.img' % (D, n)) for n in ro_hash}
    g.log = open(log, 'a')
    g.check('i:sata-and-nvme-image-hash-unchanged-by-read-only-tools', after == ro_hash, '%s' % {n: (ro_hash[n][:12], after[n][:12]) for n in ro_hash})
sys.exit(0 if g.summary() else 1)
