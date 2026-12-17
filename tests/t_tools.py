#!/usr/bin/env python3
"""Every tool: command -v + a smoke run (version/--help) with a sane exit code. usage: t_tools.py LOG"""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
log = sys.argv[1]
W = '/w'
# (binary, smoke command, allowed exit codes). Non-zero codes are the tool's own convention for "usage/--help shown".
T = [
 # imaging / rescue
 ('ddrescue', 'ddrescue --version', (0,)), ('dc3dd', 'dc3dd --version', (0,)), ('dcfldd', 'dcfldd --version', (0,)),
 ('safecopy', 'safecopy --help', (0, 1)), ('myrescue', 'myrescue -h', (0, 1, 255), r'myrescue \['), ('pv', 'pv --version', (0,)),
 ('partclone.ext4', 'partclone.ext4 --version', (0, 1)), ('fsarchiver', 'fsarchiver --version', (0,)),
 ('ewfacquire', 'ewfacquire -V', (0,)), ('ewfverify', 'ewfverify -V', (0,)), ('ewfinfo', 'ewfinfo -V', (0,)),
 # recovery
 ('testdisk', 'testdisk /version', (0,)), ('photorec', 'photorec /version', (0,)), ('fidentify', 'fidentify --help', (0, 1)),
 ('foremost', 'foremost -V', (0,)), ('scalpel', 'scalpel -V', (0, 1)), ('ext4magic', 'ext4magic -V', (0, 1)),
 ('extundelete', 'extundelete --version', (0,)), ('gpart', 'gpart -h', (0, 1)), ('fls', 'fls -V', (0,)), ('icat', 'icat -V', (0,)),
 ('mmls', 'mmls -V', (0,)), ('ntfsundelete', 'ntfsundelete --version', (0,)),
 # audit / diagnostics
 ('smartctl', 'smartctl --version', (0,)), ('nvme', 'nvme version', (0,)), ('hdparm', 'hdparm -V', (0,)), ('sdparm', 'sdparm --version', (0,)),
 ('sg_inq', 'sg_inq --version', (0,)), ('sg_format', 'sg_format --version', (0,)), ('sg_sanitize', 'sg_sanitize --version', (0,)),
 ('lsscsi', 'lsscsi --version', (0,)), ('mmc', 'mmc --help', (0, 1)), ('f3write', 'f3write --version', (0,)), ('f3read', 'f3read --version', (0,)),
 ('f3probe', 'f3probe --version', (0,)), ('ioping', 'ioping -v', (0,)), ('disktype', 'disktype', (0, 1)), ('dmidecode', 'dmidecode --version', (0,)),
 ('lspci', 'lspci --version', (0,)), ('lsusb', 'lsusb --version', (0,)), ('xxd', 'xxd -v', (0,)), ('hexedit', 'hexedit --help', (0, 1)),
 ('lsblk', 'lsblk --version', (0,)), ('blkid', 'blkid --version', (0,)), ('wipefs', 'wipefs --version', (0,)), ('blkdiscard', 'blkdiscard --version', (0,)),
 ('fstrim', 'fstrim --version', (0,)), ('badblocks', 'badblocks', (1,), r'Usage: badblocks'), ('debugfs', 'debugfs -V', (0,)), ('dumpe2fs', 'dumpe2fs -V', (0,)),
 # erase
 ('nwipe', 'nwipe --version', (0,)),
 # filesystems and containers
 ('ntfsfix', 'ntfsfix --version', (0,)), ('ntfsclone', 'ntfsclone --version', (0,)), ('ntfsinfo', 'ntfsinfo --version', (0,)), ('ntfs-3g', 'ntfs-3g --version', (0,)),
 ('mkfs.exfat', 'mkfs.exfat -V', (0, 1), r'exfatprogs version'), ('fsck.exfat', 'fsck.exfat -V', (0, 16), r'Usage|version'), ('mkfs.vfat', 'mkfs.vfat --help', (0, 1)), ('mformat', 'mformat -V', (0,)),
 ('mkfs.btrfs', 'mkfs.btrfs --version', (0,)), ('btrfs', 'btrfs --version', (0,)), ('mkfs.xfs', 'mkfs.xfs -V', (0,)), ('xfs_repair', 'xfs_repair -V', (0,)),
 ('mkfs.f2fs', 'mkfs.f2fs -V', (0,)), ('fsck.f2fs', 'fsck.f2fs -V', (0,)), ('mkfs.jfs', 'mkfs.jfs -V', (0,)), ('jfs_fsck', 'jfs_fsck -V', (0,)),
 ('mkfs.hfsplus', 'mkfs.hfsplus -h', (0, 1, 255)), ('fsck.hfsplus', 'fsck.hfsplus -h', (0, 1, 255)), ('mkudffs', 'mkudffs --version', (0, 1)), ('udfinfo', 'udfinfo --version', (0, 1)),
 ('apfsck', 'apfsck --help', (0, 1)), ('fsapfsinfo', 'fsapfsinfo -V', (0,)), ('lvm', 'lvm version', (0,)), ('mdadm', 'mdadm --version', (0,)),
 ('cryptsetup', 'cryptsetup --version', (0,)), ('kpartx', 'kpartx -V', (0, 1)), ('parted', 'parted --version', (0,)), ('gdisk', 'gdisk --version', (0,)),
 ('sgdisk', 'sgdisk --version', (0,)), ('fdisk', 'fdisk --version', (0,)), ('chntpw', 'chntpw -h', (0, 1)), ('veracrypt', 'veracrypt --text --version', (0,)),
 # shell utilities
 ('mc', 'mc --version', (0,)), ('ncdu', 'ncdu --version', (0,)), ('rsync', 'rsync --version', (0,)), ('tmux', 'tmux -V', (0,)), ('less', 'less --version', (0,)),
 ('nano', 'nano --version', (0,)), ('vi', 'vi --version', (0, 1)), ('zstd', 'zstd --version', (0,)), ('xz', 'xz --version', (0,)),
 # ours
 ('vcnvme', 'vcnvme --version', (0,)), ('diskaudit', 'diskaudit --version', (0,)), ('sdinfo', 'sdinfo --version', (0,)),
 ('rescue-help', 'rescue-help --version', (0,)), ('disk-rw', 'disk-rw --version', (0,)),
]
a = qlib.base(mem=2048) + qlib.direct(W + '/vmlinuz', W + '/initrd.img', open(W + '/cmdline.default').read().strip() + ' console=ttyS0,115200') \
    + qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True)
g = vct.Guest(a, log); g.wait_shell(900)
names = ' '.join(t[0] for t in T)
out = g.run('for t in %s; do p=$(command -v $t) && echo "FOUND $t $p" || echo "MISSING $t"; done' % names)
found = set(re.findall(r'^FOUND (\S+)', out, re.M))
for ent in T:
    name, cmd, ok = ent[:3]; pat = ent[3] if len(ent) > 3 else None
    if name not in found:
        g.check('tool:%s' % name, False, 'command not found'); continue
    o, rc = g.rc('timeout 20 %s 2>&1 | head -3' % cmd.replace("'", ''))
    # rc of the pipeline is head's; run again for the exit code of the tool itself
    o2, rc2 = g.rc('timeout 20 %s >/dev/null 2>&1' % cmd)
    g.check('tool:%s' % name, rc2 in ok and (pat is None or re.search(pat, o) is not None), 'rc=%d allowed=%s%s | %s' % (rc2, ok, ' pattern=%s' % pat if pat else '', ' / '.join(l.strip() for l in o.strip().splitlines()[:2])[:120]))
# must be absent
out = g.run('for t in python3 python sudo curl wget ssh sshd gpg gpg2 dirmngr nmcli ip ifconfig nft iptables dhclient wpa_supplicant; do command -v $t >/dev/null && echo "PRESENT $t"; done; echo END; command -v perl')
g.check('absent:python3,sudo,curl,wget,ssh,gpg,nmcli,ip,nft,wpa', 'PRESENT' not in out, out.strip())
g.note('perl is present: perl-base is an Essential Debian package (dpkg depends on it); not removed')
out = g.run('for m in ntfs3 exfat f2fs hfsplus udf xfs btrfs jfs ext4 vfat nvme usb_storage uas sdhci_pci sdhci rtsx_pci_sdmmc rtsx_usb_sdmmc mmc_block dm_crypt md_mod raid1 vmd thunderbolt xhci_pci ahci virtio_blk hid_generic isofs squashfs overlay; do if modprobe -n -v $m >/tmp/m.out 2>&1; then echo "OK $m $(head -1 /tmp/m.out | cut -c1-90)"; else echo "MISSING $m"; fi; done')
g.check('kernel-modules-for-storage-input-fs-present', 'MISSING' not in out, ' '.join(re.findall(r'MISSING \S+', out)))
# laptop input: really load the modules (modprobe -n cannot see a dependency that depmod dropped)
out = g.run('for m in i2c_hid_acpi hid_multitouch usbhid; do modprobe $m 2>&1 || echo "LOADFAIL $m"; done; lsmod | grep -cE "^(i2c_hid_acpi|hid_multitouch|usbhid) "')
g.check('laptop-input-modules-load(i2c-hid,hid-multitouch,usbhid)', 'LOADFAIL' not in out and out.strip().splitlines()[-1].strip() == '3', out.strip())
g.close(); sys.exit(0 if g.summary() else 1)
