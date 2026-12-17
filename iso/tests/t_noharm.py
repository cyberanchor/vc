#!/usr/bin/env python3
"""Do-no-harm hash test. usage: t_noharm.py ENTRY LOG [poison]    ENTRY = default | forensic
Boots the ISO's real kernel command line of that entry with 10 attached disks, waits >=120 s, inspects every disk
with lsblk/blkid/diskaudit, powers off, compares sha256 of every image before/after.
'poison' = negative control: the guest writes one sector to the FAT32 disk, the comparison must notice."""
import sys, os, time, hashlib, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
entry, log = sys.argv[1:3]
poison = len(sys.argv) > 3 and sys.argv[3] == 'poison'
W = '/w'; D = W + '/disks'
imgs = {'ext4d': 'EXT4DIRTY1', 'ntfsd': 'NTFSDIRTY1', 'fat32': 'FAT32DISK1', 'swap': 'SWAPDISK01', 'lvm': 'LVMDISK001',
        'md1': 'MDDISK0001', 'md2': 'MDDISK0002', 'luks': 'LUKSDISK001', 'vc': 'VCDISK00001', 'nvme': 'NVMEDISK001', 'sd': 'SDCARD'}
scratch = {'rw1': 'RWSCRATCH1', 'ro2': 'ROSCRATCH2'}
for n in scratch:
    os.system('rm -f %s/%s.img; truncate -s 32M %s/%s.img' % (D, n, D, n))
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()
before = {n: sha('%s/%s.img' % (D, n)) for n in list(imgs) + list(scratch)}
cmd = open('%s/cmdline.%s' % (W, entry)).read().strip() + ' console=ttyS0,115200'
a = qlib.base(mem=3072, mon=W + '/mon-noharm.sock') + qlib.direct(W + '/vmlinuz', W + '/initrd.img', cmd) + qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True)
for n, ser in imgs.items():
    if n == 'nvme': a += qlib.nvme(D + '/nvme.img', 'nv0', ser)
    elif n == 'sd': a += qlib.sdcard(D + '/sd.img', 'sd0')
    else: a += qlib.virtio('%s/%s.img' % (D, n), n, ser)
for n, ser in scratch.items(): a += qlib.virtio('%s/%s.img' % (D, n), n, ser)
g = vct.Guest(a, log)
g.wait_shell(900)
t0 = time.time()
out = g.run('cat /proc/cmdline')
g.check('cmdline-matches-entry', ('vcforensic' in out) == (entry == 'forensic'), out.strip()[-120:])
g.check('cmdline-names-the-live-medium', 'live-media=/dev/disk/by-label/VCNVME_LIVE' in out)
out = g.run('findmnt -rno SOURCE,TARGET,FSTYPE /run/live/medium /run/live/rootfs 2>&1; lsblk -o NAME,SIZE,RO,FSTYPE,SERIAL')
g.note('live medium mount above')
time.sleep(max(0, 125 - (time.time() - t0)))
g.note('waited %.0f s after the shell appeared' % (time.time() - t0))
if poison:
    g.run('d=$(lsblk -dno NAME,SERIAL | awk \'$2=="FAT32DISK1"{print $1}\'); dd if=/dev/urandom of=/dev/$d bs=512 seek=100 count=1 oflag=direct,sync status=none; echo poisoned $d')
# --- inspect every disk (read-only commands only) -----------------------------
g.run('lsblk -o NAME,SIZE,RO,FSTYPE,LABEL,SERIAL,MOUNTPOINTS; lsblk -f')
g.run('blkid; blkid -p /dev/disk/by-id/* 2>/dev/null | head -0; for d in $(lsblk -dnpo NAME | grep -vE "loop|zram"); do blkid -p $d; done')
out = g.run('for d in $(lsblk -dnpo NAME,SERIAL | grep -E "(EXT4DIRTY1|NTFSDIRTY1|FAT32DISK1|SWAPDISK01|LVMDISK001|MDDISK000[12]|LUKSDISK001|VCDISK00001|NVMEDISK001|SCRATCH)" | cut -d" " -f1) /dev/mmcblk0; do diskaudit $d -o /tmp/audit >/tmp/audit.$$.log 2>&1; echo "diskaudit $d rc=$?"; done', 600)
g.check('diskaudit-ran-on-all-disks', len(re.findall(r'rc=0', out)) >= 11, ' '.join(re.findall(r'diskaudit \S+ rc=\d+', out)))
g.run('cat /tmp/audit/*nvme0n1*/summary.txt 2>/dev/null | head -20')
# --- harm indicators ---------------------------------------------------------------
out = g.run('swapon --show; echo END')
g.check('swapon-empty', out.strip().splitlines()[-1].strip() == 'END' and len(out.strip().splitlines()) == 1, out.strip()[:200])
out = g.run('ls /dev/md* 2>&1; cat /proc/mdstat')
g.check('no-md-devices', 'No such file' in out and 'md0' not in out.split('Personalities')[-1].replace('No such file', ''), out.strip()[:200])
out = g.run('dmsetup ls 2>&1; lvs 2>&1 | head -3; ls /dev/mapper')
g.check('dmsetup-ls-empty', 'No devices found' in out, out.strip()[:200])
out = g.run('lvs --noheadings -o lv_name,lv_attr 2>&1; echo END')
g.check('no-active-lv', not re.search(r'lvtest\s+\S{4}a', out), out.strip()[:200])
out = g.run("findmnt -rno SOURCE,TARGET | grep -E '^/dev/(vd|nvme|mmcblk|sd|dm-|md)' ; echo END")
live = g.run("lsblk -dno NAME,SERIAL | awk '$2==\"LIVESTICK1\"{print $1}'").strip().splitlines()[-1].strip()
lines = [l for l in out.strip().splitlines() if l.strip() not in ('', 'END') and not l.startswith('/dev/%s' % live)]
g.check('no-attached-disk-mounted', not lines, str(lines))
out = g.run('systemctl list-units --all --no-legend | grep -iE "fsck|swap|lvm2|mdadm|md[0-9]|cryptsetup|udisks|fstrim|smartd|e2scrub" | head -20; echo END')
g.note('storage-related units above (masked/inactive expected)')
out = g.run("dmesg | grep -E 'EXT4-fs|XFS \\(|BTRFS|ntfs|NTFS|FAT-fs|ISO 9660|SQUASHFS|squashfs|F2FS|mounted filesystem|JBD2' | head -20; echo END")
g.note('filesystem kernel messages above: only the live medium (iso9660/squashfs/overlay) may appear')
bad = [l for l in out.splitlines() if re.search(r'EXT4-fs|XFS \(|BTRFS|NTFS|ntfs|FAT-fs|F2FS|JBD2', l)]
g.check('no-kernel-filesystem-mount-of-attached-disks', not bad, str(bad[:3]))
if entry == 'forensic':
    out = g.run('for d in $(lsblk -nrpo NAME,TYPE | awk \'($2=="disk" || $2=="part") && $1 !~ /fd[0-9]/{print $1}\'); do echo "$d $(blockdev --getro $d)"; done')
    rows = [l.split() for l in out.strip().splitlines() if l.startswith('/dev/')]
    nonro = [r[0] for r in rows if r[1] != '1']
    g.check('forensic-all-block-devices-ro', len(rows) >= 12 and not nonro, 'not read-only: %s' % nonro)
    out, rc = g.rc('d=$(lsblk -dno NAME,SERIAL | awk \'$2=="ROSCRATCH2"{print $1}\'); dd if=/dev/urandom of=/dev/$d bs=512 count=1 oflag=direct 2>&1')
    g.check('forensic-write-fails', 'RC=0' not in out and re.search(r'Operation not permitted|Read-only|Permission', out) is not None, out.strip()[:200])
    out = g.run('disk-rw; disk-rw /dev/disk/by-id/virtio-RWSCRATCH1; disk-rw')
    out2, rc = g.rc('d=$(lsblk -dno NAME,SERIAL | awk \'$2=="RWSCRATCH1"{print $1}\'); dd if=/dev/urandom of=/dev/$d bs=512 seek=10 count=1 oflag=direct,sync 2>&1; echo $d')
    g.check('disk-rw-allows-write-on-one-disk', 'RC=0' in out2, out2.strip()[:200])
    out3, rc3 = g.rc('d=$(lsblk -dno NAME,SERIAL | awk \'$2=="ROSCRATCH2"{print $1}\'); dd if=/dev/urandom of=/dev/$d bs=512 seek=10 count=1 oflag=direct,sync; echo "DDRC=$?"; blockdev --getro /dev/$d')
    g.check('disk-rw-others-stay-ro', 'DDRC=0' not in out3 and 'DDRC=' in out3, out3.strip()[:200])
    out = g.run('vcnvme erase $(lsblk -dno NAME,SERIAL | awk \'$2=="ROSCRATCH2"{print $1}\'); echo rc=$?')
    g.check('vcnvme-refuses-readonly-disk', 'read-only' in out and 'disk-rw' in out and 'rc=1' in out, out.strip()[:250])
g.close()
after = {n: sha('%s/%s.img' % (D, n)) for n in list(imgs) + list(scratch)}
changed = [n for n in before if before[n] != after[n]]
g.log = open(log, 'a'); g.note('sha256 before/after:\n' + '\n'.join('%-6s %s %s %s' % (n, before[n][:16], after[n][:16], 'SAME' if before[n] == after[n] else 'CHANGED') for n in before))
if poison:
    g.check('hash-test-detects-deliberate-write', changed == ['fat32'], 'changed=%s' % changed)
else:
    exp = ['rw1'] if entry == 'forensic' else []
    g.check('all-images-unchanged-after-boot' if not exp else 'only-the-disk-rw-disk-changed', changed == exp, 'changed=%s expected=%s' % (changed, exp))
sys.exit(0 if g.summary() else 1)
