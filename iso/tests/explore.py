#!/usr/bin/env python3
"""Developer tool: boot the ISO (CD or direct kernel), run the commands of a file in the first shell (initramfs or root), print the output.
usage: explore.py cd|direct|direct-usb COMMANDFILE [extra kernel args]"""
import sys, os, time, pexpect
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import qlib
mode, cf = sys.argv[1:3]; extra = ' '.join(sys.argv[3:])
W = '/w'
a = qlib.base(mem=2048)
if mode == 'cd': a += qlib.live_cdrom(W + '/test.iso')
else:
    a += qlib.direct(W + '/vmlinuz', W + '/initrd.img', open(W + '/cmdline.default').read().strip() + ' console=ttyS0,115200 ' + extra) + qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True)
if os.environ.get('EXPLORE_DISKS'):
    for i in range(int(os.environ['EXPLORE_DISKS'])):
        os.system('rm -f /w/ex%d.img; truncate -s 192M /w/ex%d.img' % (i, i)); a += qlib.virtio('/w/ex%d.img' % i, 'x%d' % i, 'EXPLORE%02d' % i)
c = pexpect.spawn(a[0], a[1:], encoding='utf-8', codec_errors='replace', timeout=240)
c.logfile_read = sys.stdout
c.expect([r'\(initramfs\) ', r'login: ', r'# $', 'RDYNOW'], timeout=300)
time.sleep(2)
for line in open(cf).read().splitlines():
    if not line.strip(): continue
    c.sendline(line); time.sleep(1.5)
    try: c.expect(r'(\(initramfs\) |# )', timeout=30); time.sleep(1)
    except Exception: pass
c.terminate(force=True)
