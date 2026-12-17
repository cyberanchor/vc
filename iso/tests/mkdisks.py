#!/usr/bin/env python3
"""Create the test disk images (inside the qemu container): boot the ISO, build structures,
SIGKILL the VM while ext4 + NTFS are mounted. usage: mkdisks.py LOG   (needs /w/vmlinuz,/w/initrd.img,/w/iso.iso,/w/payload.tar)"""
import sys, os, signal, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vmtest as vm
log = sys.argv[1]
D = vm.W + '/disks'
os.makedirs(D, exist_ok=True)
spec = [('ext4d', 128, 'EXT4DIRTY1'), ('ntfsd', 128, 'NTFSDIRTY1'), ('fat32', 64, 'FAT32DISK1'), ('swap', 128, 'SWAPDISK01'),
        ('lvm', 128, 'LVMDISK001'), ('md1', 128, 'MDDISK0001'), ('md2', 128, 'MDDISK0002'), ('luks', 64, 'LUKSDISK001'),
        ('vc', 64, 'VCDISK00001')]
a = vm.live_direct()
for n, mb, ser in spec:
    vm.make_image('%s/%s.img' % (D, n), mb)
    a += vm.virtio('%s/%s.img' % (D, n), n, ser)
for n, mb in (('nvme', 128), ('sd', 64)):
    vm.make_image('%s/%s.img' % (D, n), mb)
a += vm.nvme(D + '/nvme.img', 'nv0', 'NVMEDISK001') + vm.sdcard(D + '/sd.img', 'sd0')
a += vm.virtio(vm.W + '/inject.tar', 'inj', 'INJECT01', ro=True)
g = vm.Guest(a, log)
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
