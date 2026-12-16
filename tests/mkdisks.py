#!/usr/bin/env python3
"""Create the test disk images (inside the qemu container): boot the ISO, build structures,
SIGKILL the VM while ext4 + NTFS are mounted. usage: mkdisks.py LOG   (needs /w/vmlinuz,/w/initrd.img,/w/iso.iso,/w/payload.tar)"""
import sys, os, signal, time, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
log = sys.argv[1]
W = '/w'; D = W + '/disks'
os.makedirs(D, exist_ok=True)
spec = [('ext4d', 128, 'EXT4DIRTY1'), ('ntfsd', 128, 'NTFSDIRTY1'), ('fat32', 64, 'FAT32DISK1'), ('swap', 128, 'SWAPDISK01'),
        ('lvm', 128, 'LVMDISK001'), ('md1', 128, 'MDDISK0001'), ('md2', 128, 'MDDISK0002'), ('luks', 64, 'LUKSDISK001'),
        ('vc', 64, 'VCDISK00001')]
a = qlib.base(mem=3072)
a += qlib.direct(W + '/vmlinuz', W + '/initrd.img', open(W + '/cmdline.default').read().strip() + ' console=ttyS0,115200')
a += qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True)
for n, mb, ser in spec:
    subprocess.check_call(['rm', '-f', '%s/%s.img' % (D, n)]); subprocess.check_call(['truncate', '-s', '%dM' % mb, '%s/%s.img' % (D, n)])
    a += qlib.virtio('%s/%s.img' % (D, n), n, ser)
for n, mb in (('nvme', 128), ('sd', 64)):
    subprocess.check_call(['rm', '-f', '%s/%s.img' % (D, n)]); subprocess.check_call(['truncate', '-s', '%dM' % mb, '%s/%s.img' % (D, n)])
a += qlib.nvme(D + '/nvme.img', 'nv0', 'NVMEDISK001') + qlib.sdcard(D + '/sd.img', 'sd0')
a += qlib.virtio('/w/inject.tar', 'inj', 'INJECT01', ro=True)
g = vct.Guest(a, log)
g.wait_shell(900)
g.run("inj=$(lsblk -dno NAME,SERIAL | awk '$2==\"INJECT01\"{print $1}'); mkdir -p /root/t; tar -xf /dev/$inj -C /root/t; ls /root/t")
g.c.sendline('bash /root/t/prep.sh; echo PREP-END-RC=$?')
g.c.expect(r'PREP-END-RC=(\d+)', timeout=900)
print('prep rc', g.c.match.group(1))
time.sleep(1)
g.c.kill(signal.SIGKILL)   # hard kill with ext4 + NTFS still mounted
time.sleep(2); g.log.close()
import ntfsdirty
res = ntfsdirty.set_dirty(D + '/ntfsd.img')
open(log, 'a').write('\n#### NTFS image: VOLUME_IS_DIRTY set by hand: %s\n' % (res,))
print('ntfs dirty:', res)
