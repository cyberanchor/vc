#!/usr/bin/env python3
"""vcnvme regression (port of the original Russian-message tests t1/t2/t3 to the English tool).
usage: t_vcnvme.py LOG    Live medium = ISO on a USB stick (usb-storage); NVMe 512M TESTNVME01; USB data disk USBDISK01;
virtio disk BUSY01 (mounted); virtio disk ROTEST01 (set read-only)."""
import sys, os, re, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
log = sys.argv[1]
W = '/w'; D = W + '/vdisks'; os.makedirs(D, exist_ok=True)
for n, mb in (('nvme', 512), ('usb', 256), ('busy', 128), ('ro', 64)):
    os.system('rm -f %s/%s.img; truncate -s %dM %s/%s.img' % (D, n, mb, D, n))
a = qlib.base(mem=4096) + qlib.direct(W + '/vmlinuz', W + '/initrd.img', open(W + '/cmdline.default').read().strip() + ' console=ttyS0,115200') \
    + qlib.usbbus() + qlib.usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True) + qlib.usb(D + '/usb.img', 'u2', 'USBDISK01') \
    + qlib.virtio(D + '/busy.img', 'b0', 'BUSY01') + qlib.virtio(D + '/ro.img', 'r0', 'ROTEST01') + qlib.nvme(D + '/nvme.img', 'nv0', 'TESTNVME01')
g = vct.Guest(a, log); g.wait_shell(900)
c = g.c; r = g.run; check = g.check; note = g.note
def ex(p, t=120): return c.expect(p, timeout=t)
CONF = r'to confirm: '
PW = 'Correct-Horse-Battery-Staple-2026'; PW2 = 'Another-Long-Passphrase-For-Test-2'; PW3 = 'Third-Passphrase-Without-Prompt-3'; PW4 = 'Wizard-Passphrase-Only-No-Keyfile'
out = r('vcnvme --version; vcnvme --help | head -3; vcnvme --help | tail -2')
check('version-1.1.0', 'vcnvme 1.1.0' in out and 'set -euo' not in out)
out = r('vcnvme list; echo rc=$?'); check('list', 'nvme0n1' in out and 'rc=0' in out and 'DISK' in out and 'busy' in out and 'free' in out)
r("echo -n MARKER-NVME | dd of=/dev/nvme0n1 conv=notrunc status=none; sync; head -c 11 /dev/nvme0n1; echo")
out = r('vcnvme info nvme0n1; echo rc=$?'); check('info-ns', 'TESTNVME01' in out and 'rc=0' in out and 'format' in out.lower() and 'Namespaces:' in out)
out = r('vcnvme info nvme0; echo rc=$?'); check('info-ctrl', 'TESTNVME01' in out and 'rc=0' in out)
out = r('nvme list-ns /dev/nvme0; vcnvme info nvme0n1 | grep -a "Namespaces"'); check('ns-count', re.search(r'Namespaces:\s+1\s', out) is not None)
live = r("lsblk -dno NAME,SERIAL | awk '$2==\"LIVESTICK1\"{print $1}'").strip().splitlines()[-1].strip()
usb = r("lsblk -dno NAME,SERIAL | awk '$2==\"USBDISK01\"{print $1}'").strip().splitlines()[-1].strip()
bz = r("lsblk -dno NAME,SERIAL | awk '$2==\"BUSY01\"{print $1}'").strip().splitlines()[-1].strip()
ro = r("lsblk -dno NAME,SERIAL | awk '$2==\"ROTEST01\"{print $1}'").strip().splitlines()[-1].strip()
note('live=%s usb=%s busy=%s ro=%s' % (live, usb, bz, ro))
# --- refusals before any change ---
out = r('vcnvme erase %s; echo rc=$?' % live); check('refuse-live-medium', 'must not be touched' in out and 'rc=1' in out)
r("printf 'label: gpt\\n,,L\\n' | sfdisk -q /dev/%s; mkfs.ext4 -q /dev/%s1; mkdir -p /mnt/b; mount /dev/%s1 /mnt/b; lsblk /dev/%s" % (bz, bz, bz, bz))
out = r('vcnvme erase %s; echo rc=$?' % bz); check('refuse-mounted', 'must not be touched' in out and 'rc=1' in out)
out = r('vcnvme info %s1; echo rc=$?' % bz); check('refuse-partition', 'not a whole disk' in out and 'rc=1' in out)
out = r('vcnvme create %s1; echo rc=$?' % bz); check('refuse-partition-create', 'not a whole disk' in out and 'rc=1' in out)
r('umount /mnt/b')
r('blockdev --setro /dev/%s; blockdev --getro /dev/%s' % (ro, ro))
for sub in ('erase', 'create', 'passwd'):
    out = r('vcnvme %s %s; echo rc=$?' % (sub, ro)); check('refuse-readonly-%s' % sub, 'read-only' in out and 'disk-rw /dev/%s' % ro in out and 'rc=1' in out and 'confirm' not in out, out.strip()[:160])
out = r('vcnvme mount %s; echo rc=$?' % ro); check('refuse-readonly-mount-rw', 'read-only' in out and 'rc=1' in out)
out = r('disk-rw /dev/%s; blockdev --getro /dev/%s; vcnvme info %s | head -3; echo rc=$?' % (ro, ro, ro)); check('disk-rw-lifts-flag', re.search(r'^0\s*$', out, re.M) is not None and 'rc=0' in out)
note('CMD: erase wrong serial')
c.sendline('vcnvme erase nvme0n1; echo rc=$?'); ex(CONF); c.sendline('TESTNVME02'); ex(r'VCP> $')
check('wrong-serial', 'did not match' in c.before and 'rc=1' in c.before)
out = r('head -c 11 /dev/nvme0n1; echo'); check('wrong-serial-untouched', 'MARKER-NVME' in out)
out = r('vcnvme erase nvme0n1 --method block; echo rc=$?'); check('unsupported-method-refused-before-confirm', 'does not support method block' in out and 'confirm' not in out and 'rc=1' in out)
out = r('vcnvme erase nvme0n1 --method bogus; echo rc=$?'); check('bogus-method', 'unknown method' in out and 'rc=1' in out)
out = r('head -c 11 /dev/nvme0n1; echo'); check('marker-intact-after-refusals', 'MARKER-NVME' in out)
# --- erase auto ---
note('CMD: erase auto')
c.sendline('vcnvme erase nvme0n1; echo rc=$?'); ex(CONF); pre = c.before; c.sendline('TESTNVME01'); ex(r'VCP> $', 600)
out = c.before; check('erase-auto-format', 'erase done (format)' in out and 'rc=0' in out and '--force' in out and 'ALL DATA ON THIS DISK WILL BE DESTROYED' in pre and 'TESTNVME01' in pre, 'warning+serial shown before the prompt: %s' % ('ALL DATA' in pre))
out = r('head -c 11 /dev/nvme0n1 | od -An -c'); check('erase-marker-gone', 'M   A   R' not in out)
# --- create ---
note('CMD: create')
c.sendline('vcnvme create nvme0n1 --keyfile /root/keys/vault.key --pim 12; echo rc=$?')
ex(r'Create it\? \[y/N\] '); c.sendline('y'); ex(CONF, 120); c.sendline('TESTNVME01')
ex(r'New password: '); c.sendline(PW); ex(r'Repeat password: '); c.sendline(PW)
ex(r'VCP> $', 1800); check('create', 'volume created' in c.before and 'rc=0' in c.before)
r('ls -l /root/keys; veracrypt -t -l; echo rc=$?')
def mount(pw, kf=True, extra='', ok=True, name='mount', pim='--pim 12'):
    note('CMD: mount %s %s' % (name, extra))
    c.sendline('vcnvme mount nvme0n1 %s %s %s; echo rc=$?' % ('--keyfile /root/keys/vault.key' if kf else '', pim, extra))
    ex(r'Password: '); c.sendline(pw); ex(r'VCP> $', 600); o = c.before
    check(name, ('mounted: /mnt/vault' in o and 'rc=0' in o) if ok else ('rc=0' not in o and 'rc=' in o)); return o
mount(PW)
r("echo hello > /mnt/vault/hello.txt; dd if=/dev/urandom of=/mnt/vault/rnd bs=1M count=30 status=none; sync; sha256sum /mnt/vault/rnd | tee /root/h1; findmnt /mnt/vault; blkid /dev/mapper/veracrypt1")
out = r('vcnvme status; echo rc=$?'); check('status', 'does not pass through' in out and 'rc=0' in out)
out = r('vcnvme erase nvme0n1; echo rc=$?'); check('refuse-mounted-vc', 'must not be touched' in out and 'rc=1' in out)
out = r('vcnvme create nvme0n1; echo rc=$?'); check('refuse-create-mounted', 'must not be touched' in out and 'rc=1' in out)
out = r('vcnvme passwd nvme0n1; echo rc=$?'); check('passwd-refused-mounted', 'must not be touched' in out or 'unmount the volume first' in out, out.strip()[:160])
out = r('vcnvme list'); check('list-shows-busy', re.search(r'nvme0n1.*busy', out) is not None)
c.sendline('vcnvme mount nvme0n1; echo rc=$?'); ex(r'VCP> $'); check('refuse-double-mount', 'already mounted' in c.before)
out = r('vcnvme umount /mnt/vault; echo rc=$?'); check('umount-mnt', 'rc=0' in out)
out = r('veracrypt -t -l; echo rc=$?'); check('umounted', 'rc=1' in out)
mount(PW2, ok=False, name='wrong-password-refused')
r('findmnt /mnt/vault; veracrypt -t -l; ls -A /mnt/vault')
mount(PW, extra='--ro', name='mount-ro')
out = r('touch /mnt/vault/x; echo rc=$?; sha256sum /mnt/vault/rnd; cat /root/h1'); check('mount-ro-is-readonly', 'Read-only' in out or 'rc=1' in out)
out = r('vcnvme umount nvme0n1; echo rc=$?'); check('umount-disk', 'rc=0' in out)
out = r('vcnvme check nvme0n1; echo rc=$?')
vals = [float(x) for x in re.findall(r'(?:start|middle|end):\s+([0-9.]+)', out)]
check('check-chi2-random', len(vals) == 3 and all(150 < v < 400 for v in vals) and 'rc=0' in out, str(vals))
# --- passwd (interactive prompt order) ---
PROMPTS = [r'Enter password[^\r\n:]*: ', r'Enter current PIM[^\r\n:]*: ', r'Enter keyfile[^\r\n:]*: ', r'Enter new password[^\r\n:]*: ',
           r'Re-enter password[^\r\n:]*: ', r'Enter new PIM[^\r\n:]*: ', r'Keep current keyfiles\?[^\r\n]*: ', r'Enter new keyfile[^\r\n:]*: ', r'VCP> $']
def passwd(args, cur, new, keyfile_answers, name):
    note('CMD: passwd ' + name)
    c.sendline('vcnvme passwd nvme0n1 %s; echo rc=$?' % args)
    seq = []; kfa = list(keyfile_answers)
    for i in range(20):
        k = ex(PROMPTS, 900); seq.append(k)
        if k == 0: c.sendline(cur)
        elif k in (1, 5): c.sendline('12')
        elif k == 2: c.sendline(kfa.pop(0) if kfa else '')
        elif k in (3, 4): c.sendline(new)
        elif k == 6: c.sendline('')
        elif k == 7: c.sendline('')
        else: break
    note('prompt seq %s' % seq)
    check(name, 'rc=0' in c.before and 6 in seq and 8 in seq, str(seq)); return seq
seq = passwd('', PW, PW2, ['/root/keys/vault.key', ''], 'passwd-interactive-keyfile')
check('passwd-prompt-order', seq.index(0) < seq.index(1) < seq.index(2) < seq.index(3) < seq.index(4) < seq.index(5) < seq.index(6), str(seq))
mount(PW, ok=False, name='old-pw-refused-after-passwd')
mount(PW2, kf=False, ok=False, name='keyfile-still-required')
mount(PW2, name='new-pw-ok')
out = r('sha256sum /mnt/vault/rnd; cat /root/h1; cat /mnt/vault/hello.txt'); hs = re.findall(r'^([0-9a-f]{64})', out, re.M)
check('data-intact-after-passwd', len(hs) >= 2 and hs[0] == hs[1] and 'hello' in out)
r('vcnvme umount nvme0n1; echo rc=$?')
seq = passwd('--keyfile /root/keys/vault.key', PW2, PW3, [], 'passwd-with-keyfile-option')
check('passwd-no-keyfile-prompt-with-option', 2 not in seq)
mount(PW3, name='pw3-ok'); r('vcnvme umount; echo rc=$?')
out = r('vcnvme passwd nvme0n1 --keyfile /nonexistent; echo rc=$?'); check('passwd-missing-keyfile', 'no such keyfile' in out and 'rc=1' in out)
# --- wizard ---
note('CMD: wizard')
acc = []
def exa(p, t=120):
    k = ex(p, t); acc.append(c.before); return k
c.sendline('vcnvme; echo rc=$?')
exa(r'Which disk to use[^\r\n]*\? '); c.sendline('nvme0n1'); exa(CONF); c.sendline('TESTNVME01')
exa(r'1/3[^\r\n]*\[y/N\] '); c.sendline('y')
exa(r'2/3[^\r\n]*\[y/N\] ', 900); c.sendline('y')
exa(r'Keyfile \(path[^\r\n]*: '); c.sendline('')
exa(r'PIM \(Enter[^\r\n]*: '); c.sendline('')
k = exa([CONF, r'New password: '])
if k == 0: note('UNEXPECTED second confirmation'); c.sendline('TESTNVME01'); exa(r'New password: ')
c.sendline(PW4); exa(r'Repeat password: '); c.sendline(PW4)
exa(r'3/3[^\r\n]*\[y/N\] ', 1800); c.sendline('y')
exa(r'Password: '); c.sendline(PW4); exa(r'VCP> $', 600); out = ''.join(acc)
check('wizard', 'mounted: /mnt/vault' in out and 'rc=0' in out and 'erase done' in out and 'volume created' in out and k == 1, 'one confirmation only: %s' % (k == 1))
out = r('ls -A /mnt/vault; vcnvme status; vcnvme umount; echo rc=$?'); check('wizard-umount', 'rc=0' in out and 'lost+found' in out)
mount(PW4, kf=False, pim='', name='wizard-volume-remount'); r('vcnvme umount; echo rc=$?')
# --- USB (non-NVMe) path ---
out = r('lsblk -D /dev/%s; vcnvme info %s; echo rc=$?' % (usb, usb)); check('info-usb', 'not an NVMe device' in out and 'rc=0' in out)
out = r('vcnvme erase %s --method format; echo rc=$?' % usb); check('usb-format-refused', 'only --method discard is available' in out and 'rc=1' in out)
note('CMD: erase usb')
c.sendline('vcnvme erase %s; echo rc=$?' % usb); ex(CONF); c.sendline('USBDISK01'); ex(r'VCP> $', 600)
check('usb-erase-discard', 'rc=0' in c.before and 'TRIM' in c.before, c.before.strip()[-200:])
g.close(); sys.exit(0 if g.summary() else 1)
