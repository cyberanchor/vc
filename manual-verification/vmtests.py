#!/usr/bin/env python3
# MIT License, (c) 2026 cyberanchor. Test harness for the VeraCrypt manual.
#
# Boots the live ISO (Debian 13 + official VeraCrypt 1.26.31 console binary, hdparm, nvme-cli)
# in QEMU/KVM and runs the manual's commands against test disks, driving interactive prompts
# with pexpect. Everything the guest prints goes to the log given as argv[1].
# Test-only differences from the manual: device names are looked up by serial number,
# passwords are typed into the 'read -rsp' prompts by pexpect, VeraCrypt progress lines are
# removed from the log afterwards.
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pexpect, vct

LOG = sys.argv[1]
ONLY = set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None

def argv():
    a = ['qemu-system-x86_64', '-enable-kvm', '-cpu', 'host', '-smp', '4', '-m', '3072', '-nographic', '-no-reboot',
         '-kernel', '/w/vmlinuz', '-initrd', '/w/initrd.img',
         '-append', 'boot=live components console=ttyS0,115200 locales=en_US.UTF-8 keyboard-layouts=us',
         '-device', 'qemu-xhci,id=xhci',
         '-drive', 'if=none,id=live,file=/iso.iso,format=raw,readonly=on',
         '-device', 'usb-storage,bus=xhci.0,drive=live,serial=LIVESTICK1',
         '-device', 'ich9-ahci,id=ahci']
    for i, (f, ser) in enumerate([('/w/disk1.img', 'VCSATA1'), ('/w/disk2.img', 'VCSATA2'), ('/w/disk3.img', 'VCSATA3')]):
        a += ['-drive', 'file=%s,if=none,id=sd%d,format=raw' % (f, i),
              '-device', 'ide-hd,bus=ahci.%d,drive=sd%d,serial=%s' % (i, i, ser)]
    a += ['-drive', 'file=/w/nvme.img,if=none,id=nv0,format=raw', '-device', 'nvme,serial=VCNVME01,drive=nv0']
    a += ['-drive', 'file=/t/inject.tar,if=none,id=inj,format=raw,readonly=on', '-device', 'virtio-blk-pci,drive=inj,serial=INJECT01']
    return a

g = vct.Guest(argv(), LOG)
g.login()
c = g.c
results = []

def note(s):
    c.logfile_read.write('\n#### %s\n' % s); c.logfile_read.flush()

def check(name, cond):
    results.append((name, bool(cond)))
    note('CHECK %s: %s' % (name, 'PASS' if cond else 'FAIL'))

def r(cmd, t=600):
    note('CMD: ' + cmd)
    return g.run(cmd, t)

PROMPT = r'VCP> $'
GENERIC = r'([^\r\n]*[:\]]) $'

def read_quiet(quiet=0.8, maxwait=900):
    """Read guest output until no new data has arrived for `quiet` seconds."""
    buf = ''; t0 = time.time()
    while time.time() - t0 < maxwait:
        try:
            d = c.read_nonblocking(65536, timeout=quiet)
            buf += d
        except pexpect.TIMEOUT:
            if buf:
                return buf
            continue
    return buf

def ix(cmd, rules, t=900, name=None):
    """Run cmd; whenever the output has been quiet and its last line ends in ': ' or ']: ', treat it as a
    prompt and answer it using rules=[(substring, reply)]; a list reply is consumed item by item.
    Returns (output, [prompts in order])."""
    note('CMD (interactive): ' + cmd)
    c.sendline(cmd)
    seq = []; out = ''; t0 = time.time(); tail = ''
    while time.time() - t0 < t:
        chunk = read_quiet(0.8, t)
        out += chunk; tail += chunk
        last = tail.replace('\r', '').split('\n')[-1]
        if last.endswith('VCP> '):
            break
        nonempty = [l for l in tail.replace('\r', '').split('\n') if l.strip()]
        if not last.strip() and nonempty and nonempty[-1].rstrip().endswith('press Enter:'):
            last = nonempty[-1]            # this prompt is followed by a newline
        if last.strip() and (re.search(r'[:\]] $', last) or last.rstrip().endswith('press Enter:')):
            p = last.strip(); seq.append(p); tail = ''
            if seq.count(p) > 6:
                note('PROMPT LOOP, aborting: %r' % p)
                for _i in range(8):
                    c.sendcontrol('c'); time.sleep(1)
                c.sendline(''); c.expect(PROMPT, timeout=60)
                break
            for sub, rep in rules:
                if sub in p:
                    if isinstance(rep, list):
                        rep = rep.pop(0) if rep else ''
                    c.sendline(rep); break
            else:
                note('UNHANDLED PROMPT: %r' % p)
                for _i in range(4):
                    c.sendcontrol('c'); time.sleep(1)
                c.sendline(''); c.expect(PROMPT, timeout=60)
                break
    note('PROMPT SEQUENCE: ' + ' | '.join(seq))
    return out, seq

def want(name):
    return ONLY is None or name in ONLY

# ---------------------------------------------------------------- setup
c.sendline('sudo -i'); time.sleep(2)
c.sendline("export PS1='VCP> '; export TERM=dumb; stty -echo cols 250"); c.expect(PROMPT)
note('SETUP: device names by serial number')
r("for s in VCSATA1 VCSATA2 VCSATA3; do echo $s=$(readlink -f /dev/disk/by-id/ata-QEMU_HARDDISK_$s); done")
D1 = r("readlink -f /dev/disk/by-id/ata-QEMU_HARDDISK_VCSATA1").strip().split()[-1]
D2 = r("readlink -f /dev/disk/by-id/ata-QEMU_HARDDISK_VCSATA2").strip().split()[-1]
D3 = r("readlink -f /dev/disk/by-id/ata-QEMU_HARDDISK_VCSATA3").strip().split()[-1]
note('MAP: D1=%s D2=%s D3=%s' % (D1, D2, D3))
PW = 'Correct-Horse-Battery-Staple-2026'
PW2 = 'Another-Long-Passphrase-For-Test-2'
HPW = 'Hidden-Passphrase-For-Test-3'
r('mkdir -p /mnt/usb /root/.local/share/keys /mnt/vault')
note('SETUP: the live image has no dosfstools/exfatprogs; mkfs.fat and mkfs.exfat from Debian 13 (dosfstools 4.2-1.2, exfatprogs 1.2.9-1+deb13u1) are injected on a read-only disk')
r("inj=$(lsblk -dno NAME,SERIAL | awk '$2==\"INJECT01\"{print $1}'); tar -xf /dev/$inj -C /usr/local/sbin; ln -sf mkfs.fat /usr/local/sbin/mkfs.vfat; ls -l /usr/local/sbin; mkfs.fat --version; mkfs.exfat --version")

# ---------------------------------------------------------------- 0: version / help / -d vs -u
if want('s0'):
    note('SECTION 0: version, help, -d / -u')
    out = r('veracrypt --version; veracrypt -t --version')
    check('version 1.26.31', 'VeraCrypt 1.26.31' in out)
    out = r("veracrypt -t --help | grep -E -- '^  (-d|-u|--hash|--new-hash|--new-pim|--new-keyfiles|--new-password|--protect-hidden|--filesystem|--fs-options|--size)'")
    check('-d marked deprecated in help', 'deprecated' in out and 'use' in out)
    r("veracrypt -t --help > /tmp/help.txt; wc -l /tmp/help.txt; grep -n -i -B1 -A6 -- '^--new-hash\\|^-C\\|^--filesystem\\|^-d,\\|^--size' /tmp/help.txt | head -80")
    r("veracrypt -t --help | sed -n '/^--filesystem=TYPE/,/^--fs-options/p;/^--hash=/,/^-k,/p;/^-d, --dismount/,/^$/p'")

# ---------------------------------------------------------------- 3: identify disk, capabilities, wipefs (SATA)
if want('s3'):
    note('SECTION 3 (SATA-only): identify, capabilities, wipefs, ATA security')
    r('lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS')
    r('lsblk -f %s' % D1)
    r('cat /sys/block/%s/device/model' % D1[5:])
    r('hdparm -I %s | grep -E "Model|Firmware|Serial"' % D1)
    r('hdparm -I %s | grep -i trim' % D1)
    r('lsblk -D %s' % D1)
    r('hdparm -I %s | grep -iE "security|erase|frozen"; echo "(rc=$?; empty output = emulated disk has no ATA Security feature set)"' % D1)
    r('hdparm -h 2>&1 | grep -i -E "security|user-master"; hdparm --security-help 2>&1 | head -40')
    note('ATA SECURITY ERASE CANNOT BE TESTED: QEMU AHCI disk does not implement the ATA Security feature set')
    out = r('hdparm --user-master u --security-set-pass NULL %s; echo rc=$?' % D1)
    check('hdparm echoes empty password for "NULL"', 'security_password: ""' in out)
    r('umount %s* 2>/dev/null || true; wipefs -a %s; echo rc=$?' % (D1, D1))
    # a leftover partition table makes VeraCrypt refuse the raw device (nvme-secure-format.md claims this)
    r('printf "label: gpt\\n,100M\\n" | sfdisk %s; lsblk %s' % (D3, D3))
    out = r('printf "%%s" "x-test-pass-1" | veracrypt -t --stdin --non-interactive --create %s --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles= --filesystem=none --random-source=/dev/urandom --quick 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"; echo rc=${PIPESTATUS[1]}' % D3)
    check('create on disk with partitions refused', 'rc=0' not in out)
    r('wipefs -a %s*; wipefs -a %s; lsblk %s' % (D3, D3, D3))

# ---------------------------------------------------------------- 3b: NVMe (new section)
if want('nvme'):
    note('SECTION NVMe: QEMU emulated NVMe (sanitize unsupported by QEMU, format works)')
    r('nvme list')
    r('nvme id-ctrl -H /dev/nvme0 | grep -A4 -iE "^sanicap|^fna"')
    r('nvme list-ns /dev/nvme0; nvme id-ns -H /dev/nvme0n1 | grep -E "LBA Format|in use"; nvme id-ns -H /dev/nvme0n1 | grep -A3 -i dlfeat; lsblk -D /dev/nvme0n1')
    r("echo -n MARKER-NVME | dd of=/dev/nvme0n1 conv=notrunc status=none; sync; head -c 11 /dev/nvme0n1; echo")
    out = r('nvme sanitize /dev/nvme0 --sanact=2; echo rc=$?')
    check('QEMU nvme: sanitize rejected (sanicap=0)', 'rc=0' not in out)
    r('LBAF=$(nvme id-ns -H /dev/nvme0n1 | sed -n "s/^LBA Format *\\([0-9]*\\).*in use.*/\\1/p"); echo LBAF=$LBAF')
    out, _ = ix('LBAF=$(nvme id-ns -H /dev/nvme0n1 | sed -n "s/^LBA Format *\\([0-9]*\\).*in use.*/\\1/p"); nvme format /dev/nvme0n1 --lbaf="$LBAF" --ses=1; echo rc=$?',
                [('(y/N)', 'y'), ('Y/n', 'y'), ('yes', 'yes')])
    check('nvme format --ses=1 succeeds, marker gone', 'rc=0' in out)
    out = r("dd if=/dev/nvme0n1 bs=1M count=8 status=none | od -An -tx1 -v | sort | uniq -c | sort -rn | head -3; lsblk -f /dev/nvme0n1; ls /dev/nvme0n1*")
    check('nvme after format reads zeros', '00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00' in out)
    r('wipefs -a /dev/nvme0n1; blkdiscard -f /dev/nvme0n1; echo blkdiscard rc=$?')
    r('nvme sanitize-log /dev/nvme0; echo rc=$?')

# ---------------------------------------------------------------- 4: keyfiles
K1 = '/mnt/usb/keyfile_a.dat'; K2 = '/root/.local/share/keys/keyfile_b.dat'
if want('s4') or True:
    note('SECTION 4.1: keyfiles')
    r('veracrypt -t --create-keyfile /mnt/usb/keyfile_a.dat --random-source=/dev/urandom')
    r('veracrypt -t --create-keyfile /root/.local/share/keys/keyfile_b.dat --random-source=/dev/urandom')
    r('chmod 600 /mnt/usb/keyfile_a.dat /root/.local/share/keys/keyfile_b.dat; sha256sum /mnt/usb/keyfile_a.dat /root/.local/share/keys/keyfile_b.dat; ls -l /mnt/usb/keyfile_a.dat')

def setvars(dev, pim, k1=K1, k2=K2):
    r('DEV=%s; PIM=%s; K1=%s; K2=%s; echo DEV=$DEV' % (dev, pim, k1, k2))

def typed(cmd, pw, ptxt, t=900, extra=None):
    """Run cmd which contains `read -rsp <ptxt>` ; type pw at the prompt."""
    note('CMD (password typed at read prompt): ' + cmd)
    c.sendline(cmd)
    c.expect(re.escape(ptxt), timeout=60)
    c.sendline(pw)
    c.expect(PROMPT, timeout=t)
    return c.before

# ---------------------------------------------------------------- 5.3 create (Argon2id) on whole raw disk D1
if want('s5') or want('s6') or want('s7') or want('s8') or want('s9') or want('s11'):
    note('SECTION 5.3: create volume on raw device (PIM=12 here to keep the test fast; PIM 31 tested in s11)')
    setvars(D1, 12)
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --create "$DEV" --volume-type=normal --encryption=AES --hash=Argon2id --pim="$PIM" --keyfiles="$K1,$K2" --filesystem=none --random-source=/dev/urandom; echo rc=$?; unset PASS',
                PW, 'Password: ')
    check('5.3 create ok', 'successfully created' in out and 'rc=0' in out)

# ---------------------------------------------------------------- 6.1 first use
if want('s6') or want('s7') or want('s8') or want('s9'):
    note('SECTION 6.1: mount without filesystem, mkfs.ext4, mount, umount')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS',
                PW, 'Password: ')
    check('6.1 mount none ok', 'rc=0' in out)
    out = r('veracrypt -t -l')
    check('6.1 list shows /dev/mapper/veracrypt1', '/dev/mapper/veracrypt1' in out)
    r('veracrypt -t -l -v')
    r('mkfs.ext4 -m 0 -L vault /dev/mapper/veracrypt1; echo rc=$?')
    r('mkdir -p /mnt/vault; mount -o noatime /dev/mapper/veracrypt1 /mnt/vault')
    out = r('echo test > /mnt/vault/.check && cat /mnt/vault/.check && rm /mnt/vault/.check')
    check('6.1 write/read ok', 'test' in out)
    # section 7 while mounted
    note('SECTION 7: TRIM checks on the mounted volume')
    r('lsblk -D %s; cat /sys/block/%s/queue/discard_granularity /sys/block/%s/queue/discard_max_bytes' % (D1, D1[5:], D1[5:]))
    out = r('lsblk -D /dev/mapper/veracrypt1')
    check('7 dm device DISC-MAX 0B', re.search(r'veracrypt1\s+\d+\s+0B\s+0B', out) is not None)
    out = r('dmsetup table | grep veracrypt; dmsetup table | grep -c allow_discards')
    check('7 no allow_discards in dmsetup table', 'allow_discards' not in out.split('veracrypt1')[-1].split('\n')[0])
    out = r('fstrim -v /mnt/vault; echo rc=$?')
    check('7 fstrim: discard not supported', 'discard operation is not supported' in out)
    r('umount /mnt/vault')
    out = r('veracrypt -t -u /dev/mapper/veracrypt1; echo rc=$?')
    check('6.1 -u /dev/mapper/veracrypt1 fails', 'No such volume is mounted' in out and 'rc=1' in out)
    out = r('veracrypt -t -u "$DEV"; echo rc=$?')
    check('6.1 -u $DEV ok', 'rc=0' in out)
    # -m nokernelcrypto: not related to TRIM
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none -m nokernelcrypto --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS',
                PW, 'Password: ')
    r('veracrypt -t -l -v | grep -E "Virtual|Mount"; ls /dev/mapper; dmsetup table')
    r('veracrypt -t -u "$DEV"; echo rc=$?')

# ---------------------------------------------------------------- 6.2 daily use, 6.3 scripts
if want('s6') or want('s11'):
    note('SECTION 6.2: daily use')
    r('rm -rf /mnt/vault2')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" /mnt/vault2 --filesystem=ext4 --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS',
                PW, 'Password: ')
    check('6.2 mountpoint must exist (1.26.31)', 'rc=1' in out and 'does not exist' in out)
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" /mnt/vault --filesystem=ext4 --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS',
                PW, 'Password: ')
    check('6.2 mount ext4 ok', 'rc=0' in out)
    r('echo data > /mnt/vault/file.txt; veracrypt -t -l; findmnt /mnt/vault')
    r('umount /mnt/vault')
    out = r('veracrypt -t -u "$DEV"; echo rc=$?; veracrypt -t -l; echo rc=$?')
    check('6.2 umount+unmount ok', 'rc=0' in out)
    note('6.2: single -u unmounts the filesystem too')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" /mnt/vault --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS', PW, 'Password: ')
    out = r('cat /mnt/vault/file.txt; veracrypt -t -u /mnt/vault; echo rc=$?; findmnt /mnt/vault; veracrypt -t -l; echo rc=$?')
    check('6.2 veracrypt -u /mnt/vault unmounts fs and device', 'data' in out and 'No volumes mounted' in out)
    note('6.2: -d (deprecated) still works')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" /mnt/vault --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS', PW, 'Password: ')
    out = r('veracrypt -t -d "$DEV"; echo rc=$?')
    r('veracrypt -t -l; echo rc=$?')

    note('SECTION 6.3: wrapper scripts, run as the unprivileged live user through sudo')
    script_mount = r'''#!/usr/bin/env bash
set -euo pipefail
DEV=%s; MNT=/mnt/vault; PIM=12
KF=/mnt/usb/keyfile_a.dat,/root/.local/share/keys/keyfile_b.dat
read -rsp 'Password: ' PASS; echo
printf '%%s' "$PASS" | sudo veracrypt -t --stdin --non-interactive \
  --mount "$DEV" "$MNT" --filesystem=ext4 --pim "$PIM" --keyfiles "$KF"
unset PASS; echo "mounted at $MNT"
''' % D1
    script_umount = r'''#!/usr/bin/env bash
set -euo pipefail
MNT=/mnt/vault; DEV=%s
sudo umount "$MNT" 2>/dev/null || true
sudo veracrypt -t --non-interactive -u "$DEV"
echo "volume unmounted"
''' % D1
    import base64
    for fn, body in (('vc-mount.sh', script_mount), ('vc-umount.sh', script_umount)):
        r("echo %s | base64 -d > /home/user/%s; chmod +x /home/user/%s; chown user /home/user/%s" % (base64.b64encode(body.encode()).decode(), fn, fn, fn))
    r('chmod 755 /mnt/usb /root /root/.local /root/.local/share /root/.local/share/keys 2>/dev/null; true')
    note('CMD (as user): ~/vc-mount.sh')
    c.sendline("su - user -c '/home/user/vc-mount.sh; echo rc=$?'")
    c.expect('Password: ', timeout=60); c.sendline(PW); c.expect(PROMPT, timeout=300)
    check('6.3 vc-mount.sh works (as user via sudo)', 'rc=0' in c.before and 'mounted at /mnt/vault' in c.before)
    r('cat /mnt/vault/file.txt; veracrypt -t -l')
    out = r("su - user -c '/home/user/vc-umount.sh; echo rc=$?'")
    check('6.3 vc-umount.sh works', 'rc=0' in out and 'volume unmounted' in out)
    r('veracrypt -t -l; echo rc=$?')

# ---------------------------------------------------------------- 8: stealth checks
if want('s8'):
    note('SECTION 8: checks after creation (volume is unmounted now)')
    r('wipefs %s; echo "wipefs rc=$?"; blkid -p %s; echo "blkid rc=$?"; fdisk -l %s; lsblk -f %s; ls %s*' % (D1, D1, D1, D1, D1))
    chi = r('''python3 - <<'EOF'
import collections
d = open('%s','rb').read(1048576)
c = collections.Counter(d)
n, k = len(d), 256
chi = sum((v - n/k)**2 for v in c.values()) * k / n
print(f'chi2 = {chi:.1f}')
EOF''' % D1)
    m = re.search(r'chi2 = ([0-9.]+)', chi)
    check('8 chi2 of first MiB is noise-like (200..320)', m and 200 < float(m.group(1)) < 320)
    r('dd if=%s bs=512 count=1 status=none | od -An -tx1 | head -2' % D1)

# ---------------------------------------------------------------- 9: password change
if want('s9'):
    note('SECTION 9: OLD (broken) command from the original manual, on a file container')
    r('rm -f /root/pw.vc')
    PWO = 'Old-Passphrase-Test-A1'; PWN = 'New-Passphrase-Test-B2'
    out = r('printf "%%s" "%s" | veracrypt -t --stdin --non-interactive --create /root/pw.vc --size=20M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles=/mnt/usb/keyfile_a.dat --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"' % PWO)
    check('9 file container created', 'successfully created' in out)
    r('DEV=/root/pw.vc; PIM=12; K1=/mnt/usb/keyfile_a.dat; K2=/mnt/usb/keyfile_a.dat; OLD="%s"; NEW="%s"' % (PWO, PWN))
    out = r('printf "%s\\n%s" "$OLD" "$NEW" | veracrypt -t --stdin --non-interactive -C "$DEV" --pim="$PIM" --new-pim="$PIM" --keyfiles="$K1" --new-keyfiles="$K1" --random-source=/dev/urandom; echo rc=$?')
    note('RESULT OF OLD COMMAND ABOVE (reported success?)')
    out = r('printf "%s" "$NEW" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim=12 --keyfiles="$K1"; echo rc=$?; veracrypt -t -l; veracrypt -t -u')
    old_new_works = 'rc=0' in out
    out2 = r('printf "%s" "$OLD" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim=12 --keyfiles="$K1"; echo rc=$?; veracrypt -t -l; veracrypt -t -u')
    old_old_works = 'rc=0' in out2
    out3 = r('veracrypt -t --non-interactive -p "" --mount "$DEV" --filesystem=none --pim=12 --keyfiles="$K1"; echo rc=$?; veracrypt -t -l; veracrypt -t -u')
    empty_works = 'rc=0' in out3
    check('9 BUG reproduced: old command leaves neither NEW nor OLD password valid', (not old_new_works) and (not old_old_works))
    check('9 BUG reproduced: volume opens with EMPTY password + keyfile', empty_works)

    note('SECTION 9: NEW procedure, interactive -C (container with 1 keyfile; keyfile NOT given on the command line)')
    r('rm -f /root/pw2.vc')
    r('printf "%%s" "%s" | veracrypt -t --stdin --non-interactive --create /root/pw2.vc --size=20M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles=/mnt/usb/keyfile_a.dat --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"' % PWO)
    note('CMD (interactive): veracrypt -t -C /root/pw2.vc --random-source=/dev/urandom')
    allout, seq = ix('veracrypt -t -C /root/pw2.vc --random-source=/dev/urandom; echo rc=$?',
                     [('Enter password', PWO), ('current PIM', '12'), ('Enter keyfile', ['/mnt/usb/keyfile_a.dat', '']),
                      ('Enter new password', PWN), ('Re-enter', PWN), ('new PIM', '12'), ('Keep current keyfiles', '')])
    note('PROMPT SEQUENCE (-C without --keyfiles): ' + ' | '.join(seq))
    check('9 interactive -C ok (rc=0)', 'rc=0' in allout)
    r('DEV=/root/pw2.vc')
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim=12 --keyfiles=/mnt/usb/keyfile_a.dat; echo rc=$?; veracrypt -t -u')
    check('9 new password opens volume', 'rc=0' in out)
    out = r('printf "%s" "' + PWO + '" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim=12 --keyfiles=/mnt/usb/keyfile_a.dat; echo rc=$?; veracrypt -t -u')
    check('9 old password no longer opens', 'rc=1' in out)
    out = r('veracrypt -t --non-interactive -p "" --mount "$DEV" --filesystem=none --pim=12 --keyfiles=/mnt/usb/keyfile_a.dat; echo rc=$?; veracrypt -t -u')
    check('9 empty password does not open', 'rc=1' in out)

    note('SECTION 9: interactive -C WITH --keyfiles on the command line (no keyfile prompt expected)')
    out, seq = ix('veracrypt -t -C /root/pw2.vc --keyfiles=/mnt/usb/keyfile_a.dat --random-source=/dev/urandom; echo rc=$?',
                  [('Enter password', PWN), ('current PIM', '12'), ('Enter new password', PWO), ('Re-enter', PWO), ('new PIM', '12'),
                   ('Keep current keyfiles', '')])
    check('9 with --keyfiles: no keyfile-open prompt', not any('Enter keyfile' in p for p in seq))
    check('9 with --keyfiles: rc=0', 'rc=0' in out)

    note('SECTION 9: change keyfiles: answer n to "Keep current keyfiles?" and give a different keyfile')
    out, seq = ix('veracrypt -t -C /root/pw2.vc --keyfiles=/mnt/usb/keyfile_a.dat --random-source=/dev/urandom; echo rc=$?',
                  [('Enter password', PWO), ('current PIM', '12'), ('Enter new password', PWN), ('Re-enter', PWN), ('new PIM', '12'),
                   ('Keep current keyfiles', 'n'), ('Enter new keyfile', ['/root/.local/share/keys/keyfile_b.dat', ''])])
    check('9 change keyfiles: rc=0', 'rc=0' in out)
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive --mount /root/pw2.vc --filesystem=none --pim=12 --keyfiles=/root/.local/share/keys/keyfile_b.dat; echo rc=$?; veracrypt -t -u')
    check('9 change keyfiles: volume now opens with keyfile B only', 'rc=0' in out)

    note('SECTION 9: volume WITHOUT keyfiles: prompt order')
    r('rm -f /root/pw3.vc; printf "%s" "' + PWO + '" | veracrypt -t --stdin --non-interactive --create /root/pw3.vc --size=20M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles= --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"')
    out, seq = ix('veracrypt -t -C /root/pw3.vc --random-source=/dev/urandom; echo rc=$?',
                  [('Enter password', PWO), ('current PIM', '12'), ('Enter keyfile', ''), ('Enter new password', PWN), ('Re-enter', PWN),
                   ('new PIM', '12'), ('Keep current keyfiles', ''), ('Enter new keyfile', [''])])
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive --mount /root/pw3.vc --filesystem=none --pim=12 -k ""; echo rc=$?; veracrypt -t -u')
    check('9 keyfile-less volume: new password works', 'rc=0' in out)

    note('SECTION 9: change KDF at the same time: --new-hash (new KDF) vs --hash (KDF used to open)')
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive -C /root/pw3.vc --pim=12 -k "" --hash=SHA-512 --new-password="' + PWN + '" --new-pim=12 --new-keyfiles="" --random-source=/dev/urandom; echo rc=$?')
    check('9 -C --hash=SHA-512 on an Argon2id volume fails (--hash selects the KDF used to OPEN)', 'rc=1' in out)
    out, seq = ix('veracrypt -t -C /root/pw3.vc --new-hash=SHA-512 --random-source=/dev/urandom; echo rc=$?',
                  [('Enter password', PWN), ('current PIM', '12'), ('Enter keyfile', ''), ('Enter new password', PWN), ('Re-enter', PWN),
                   ('new PIM', '0'), ('Keep current keyfiles', ''), ('Enter new keyfile', [''])])
    check('9 -C --new-hash=SHA-512 rc=0', 'rc=0' in out)
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive --mount /root/pw3.vc --filesystem=none --pim=0 -k ""; echo rc=$?; veracrypt -t -l -v | grep -E "KDF"; veracrypt -t -u')
    check('9 after --new-hash=SHA-512 the volume reports a non-Argon2 KDF', 'rc=0' in out and 'KDF: HMAC-SHA-512' in out or 'KDF: SHA-512' in out)

    note('SECTION 9: non-interactive alternative with --new-password / --new-pim (password visible in ps)')
    out = r('printf "%s" "' + PWN + '" | veracrypt -t --stdin --non-interactive -C /root/pw3.vc --pim=0 -k "" --new-password="' + PWO + '" --new-pim=12 --new-keyfiles="" --random-source=/dev/urandom; echo rc=$?')
    out = r('printf "%s" "' + PWO + '" | veracrypt -t --stdin --non-interactive --mount /root/pw3.vc --filesystem=none --pim=12 -k ""; echo rc=$?; veracrypt -t -u')

    note('SECTION 9: header backup and restore (interactive, on the raw device D1)')
    r('rm -f /root/hdr.bak')
    out, seq = ix('veracrypt -t --backup-headers --random-source=/dev/urandom "$DEV_D1"; echo rc=$?'.replace('$DEV_D1', D1),
                  [('randomly chosen', 'x' * 350), ('Does the volume contain', ''), ('(y=Yes/n=No)', ''), ('assword', PW), ('PIM', '12'), ('eyfile', [K1, K2, '']), ('ilename', '/root/hdr.bak'), ('ath', '/root/hdr.bak'), ('ile', '/root/hdr.bak')])
    r('ls -l /root/hdr.bak')
    r('dd if=/dev/zero of=%s bs=1K count=128 conv=notrunc status=none; sync; echo header-area-zeroed' % D1)
    MOUNTD = 'printf "%%s" "' + PW + '" | veracrypt -t --stdin --non-interactive --mount ' + D1 + ' --filesystem=none %s --pim=12 --keyfiles=' + K1 + ',' + K2 + '; echo rc=$?; veracrypt -t -l; veracrypt -t -u'
    out = r(MOUNTD % '')
    note('INFO: mount after the primary header was zeroed (no -m headerbak): see rc above')
    check('9 INFO plain mount after primary header zeroed (rc=0 means automatic fallback to the embedded backup header)', True)
    out = r(MOUNTD % '-m headerbak')
    check('9 mount with -m headerbak works with primary header zeroed', 'rc=0' in out)
    note('restore from external file')
    out, seq = ix('veracrypt -t --restore-headers %s; echo rc=$?' % D1,
                  [('randomly chosen', 'x' * 350), ('Select', '2'), ('(y=Yes/n=No)', ''), ('assword', PW), ('PIM', '12'), ('eyfile', [K1, K2, '']), ('ilename', '/root/hdr.bak'), ('ath', '/root/hdr.bak'), ('ile', '/root/hdr.bak')])
    out = r('printf "%s" "' + PW + '" | veracrypt -t --stdin --non-interactive --mount ' + D1 + ' --filesystem=none --pim=12 --keyfiles=' + K1 + ',' + K2 + '; echo rc=$?; veracrypt -t -u')
    check('9 restore from external file: volume opens normally again', 'rc=0' in out)
    note('restore from the embedded backup header (option 1)')
    r('dd if=/dev/zero of=%s bs=1K count=128 conv=notrunc status=none; sync' % D1)
    out, seq = ix('veracrypt -t --restore-headers %s; echo rc=$?' % D1,
                  [('randomly chosen', 'x' * 350), ('Select', '1'), ('(y=Yes/n=No)', ''), ('assword', PW), ('PIM', '12'), ('eyfile', [K1, K2, ''])])
    out = r('printf "%s" "' + PW + '" | veracrypt -t --stdin --non-interactive --mount ' + D1 + ' --filesystem=none --pim=12 --keyfiles=' + K1 + ',' + K2 + '; echo rc=$?; veracrypt -t -u')
    check('9 restore from embedded backup: volume opens normally again', 'rc=0' in out)

# ---------------------------------------------------------------- 5.4 hidden volume on D2
if want('s5h'):
    note('SECTION 5.4: hidden volume (fixed command: comment moved off the continuation line)')
    setvars(D2, 12)
    out = typed('read -rsp "Outer password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --create "$DEV" --volume-type=normal --encryption=AES --hash=Argon2id --pim="$PIM" --keyfiles="$K1,$K2" --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"; unset PASS',
                PW, 'Outer password: ')
    check('5.4 outer created', 'successfully created' in out)
    note('ORIGINAL 5.4 command with a # comment before the line continuation (shows breakage)')
    r("""cat > /tmp/orig54.sh <<'EOS'
echo START
echo --size=300G                            # hidden size \\
  --encryption=AES
echo AFTER
EOS
bash /tmp/orig54.sh""")
    r("""printf 'echo "args:" A \\\\\n  B   # comment after continuation target\n' > /tmp/x.sh; cat /tmp/x.sh""")
    note('real shape of the original (comment text between --size=... and the backslash)')
    r("""cat > /tmp/orig54b.sh <<'EOS'
f() { echo "argc=$#"; for a in "$@"; do echo "arg: $a"; done; }
f --create DEV \\
  --size=300G                            # hidden volume size \\
  --encryption=AES --hash=Argon2id
EOS
bash /tmp/orig54b.sh""")
    r("""cat > /tmp/fixed54.sh <<'EOS'
f() { echo "argc=$#"; for a in "$@"; do echo "arg: $a"; done; }
# hidden volume size is given by --size
f --create DEV \\
  --size=300M \\
  --encryption=AES --hash=Argon2id
EOS
bash /tmp/fixed54.sh""")
    out = typed('read -rsp "Hidden password: " HPASS; echo; printf "%s" "$HPASS" | veracrypt -t --stdin --non-interactive --create "$DEV" --volume-type=hidden --size=300M --encryption=AES --hash=Argon2id --pim="$PIM" --keyfiles="$K1,$K2" --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"; unset HPASS',
                HPW, 'Hidden password: ')
    check('5.4 hidden created', 'hidden VeraCrypt volume has been successfully created' in out)
    HP = 'veracrypt -t --protect-hidden=yes --pim="$PIM" --keyfiles="$K1,$K2" --protection-pim="$PIM" --protection-keyfiles="$K1,$K2" --filesystem=none "$DEV"; echo rc=$?'
    HR = [('hidden volume', HPW), ('Enter password', PW)]
    typed_hidden = 'read -rsp "Hidden password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" --filesystem=none --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS'
    note('5.4: hidden volume first gets its own ext4 and a secret file (normal mount with the hidden password)')
    typed(typed_hidden, HPW, 'Hidden password: ')
    r('veracrypt -t -l -v | grep -E "Type|Size|Virtual"; mkfs.ext4 -q -m 0 -L hidden /dev/mapper/veracrypt1; mount /dev/mapper/veracrypt1 /mnt/vault && echo SECRET > /mnt/vault/secret.txt && sync; umount /mnt/vault; veracrypt -t -u "$DEV"; echo rc=$?')
    note('5.4 step 3 of the CLI help: mount the outer volume WITH hidden-volume protection (outer password, then hidden password)')
    out, seq = ix(HP, HR)
    out = r('veracrypt -t -l -v | grep -E "Virtual|Type|Protected|Slot"; ls /dev/mapper')
    vdev = re.search(r'Virtual Device: (\S+)', out)
    check('5.4 protected outer mounted', vdev is not None and 'Protected: Yes' in out)
    vd = vdev.group(1) if vdev else '/dev/null'
    check('5.4 with protection the virtual device is a loop device (FUSE), not /dev/mapper', vd.startswith('/dev/loop'))
    note('5.4 step 4 with ext4 (as the original manual suggests): mkfs.ext4 reaches the protected hidden area')
    out = r('mkfs.ext4 -q -m 0 -L outer %s; echo mkfs-rc=$?; veracrypt -t -l -v | grep -E "Protected|Read-Only"' % vd)
    check('5.4 mkfs.ext4 on the protected outer volume FAILS (touches hidden area)', 'mkfs-rc=0' not in out)
    r('veracrypt -t -u "$DEV"; echo rc=$?')
    r('which mkfs.vfat mkfs.fat mkfs.exfat mkfs.ntfs; echo which-done')
    note('5.4 step 4 with FAT32 (what the VeraCrypt GUI uses for outer volumes)')
    out, seq = ix(HP, HR)
    out = r('veracrypt -t -l -v | grep -E "Virtual|Protected"')
    vd = re.search(r'Virtual Device: (\S+)', out).group(1)
    out = r('mkfs.vfat -F 32 -n OUTER %s; echo mkfs-rc=$?; veracrypt -t -l -v | grep -E "Protected|Read-Only"' % vd)
    check('5.4 mkfs.vfat -F 32 on the protected outer volume works', 'mkfs-rc=0' in out and 'damage prevented' not in out)
    r('mkdir -p /mnt/outer; mount %s /mnt/outer; echo mount-rc=$?; findmnt /mnt/outer -o SOURCE,FSTYPE' % vd)
    r('echo harmless > /mnt/outer/decoy.txt; sync; ls -l /mnt/outer')
    note('5.5: fill the outer volume until a write reaches the protected hidden area')
    out = r('dd if=/dev/zero of=/mnt/outer/big bs=1M count=900 status=none; echo dd-rc=$?; sync; veracrypt -t -l -v | grep -E "Protected|Read-Only"')
    check('5.4 writing into the hidden area is blocked ("damage prevented")', 'damage prevented' in out)
    r('umount /mnt/outer; veracrypt -t -u "$DEV"; echo rc=$?')
    note('5.4 step 4 with exFAT as well')
    out, seq = ix(HP, HR)
    out = r('veracrypt -t -l -v | grep -E "Virtual|Protected"')
    vd = re.search(r'Virtual Device: (\S+)', out).group(1)
    out = r('mkfs.exfat -L OUTER %s; echo mkfs-rc=$?; veracrypt -t -l -v | grep -E "Protected|Read-Only"' % vd)
    check('5.4 mkfs.exfat on the protected outer volume works', 'mkfs-rc=0' in out and 'damage prevented' not in out)
    r('mount %s /mnt/outer; echo mount-rc=$?; findmnt /mnt/outer -o SOURCE,FSTYPE; echo harmless2 > /mnt/outer/decoy2.txt; sync' % vd)
    out = r('dd if=/dev/zero of=/mnt/outer/big bs=1M count=900 status=none; echo dd-rc=$?; sync; veracrypt -t -l -v | grep -E "Protected|Read-Only"')
    check('5.4 exFAT: writing into the hidden area is blocked ("damage prevented")', 'damage prevented' in out)
    r('umount /mnt/outer; veracrypt -t -u "$DEV"; echo rc=$?')
    typed(typed_hidden, HPW, 'Hidden password: ')
    out = r('mount /dev/mapper/veracrypt1 /mnt/vault; cat /mnt/vault/secret.txt; umount /mnt/vault; veracrypt -t -u "$DEV"')
    check('5.4 hidden volume content intact after the outer volume was filled under protection', 'SECRET' in out)
    out = typed('read -rsp "Outer password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount "$DEV" /mnt/outer --pim="$PIM" --keyfiles="$K1,$K2"; echo rc=$?; unset PASS', PW, 'Outer password: ')
    out = r('ls /mnt/outer; veracrypt -t -u /mnt/outer')
    check('5.4 outer decoy file visible with the outer password', 'decoy2.txt' in out)

# ---------------------------------------------------------------- 11: single-volume scheme with PIM 31 + file systems + options
if want('s11'):
    note('SECTION 11: one SSD - one volume - one ext4, with the corrected step 4 (password re-entered)')
    r('umount ${DEV}* 2>/dev/null || true; DEV=%s' % D3)
    r('wipefs -a $DEV; echo rc=$?')
    r('veracrypt -t --create-keyfile /mnt/usb/keyfile.dat --random-source=/dev/urandom')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --create $DEV --volume-type=normal --encryption=AES --hash=Argon2id --pim=31 --keyfiles=/mnt/usb/keyfile.dat --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"; unset PASS',
                PW, 'Password: ')
    check('11 step 3 create (PIM 31, 1 GiB Argon2id memory)', 'successfully created' in out)
    note('ORIGINAL step 4 (after unset PASS) -> empty password; shown for the record')
    out = r('printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount $DEV --filesystem=none --pim=31 --keyfiles=/mnt/usb/keyfile.dat; echo rc=$?')
    check('11 original step 4 fails (PASS is empty)', 'rc=1' in out)
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount $DEV --filesystem=none --pim=31 --keyfiles=/mnt/usb/keyfile.dat; echo rc=$?; unset PASS',
                PW, 'Password: ', t=900)
    check('11 corrected step 4 mounts', 'rc=0' in out)
    r('mkfs.ext4 -q -m 0 -L vault /dev/mapper/veracrypt1; veracrypt -t -u $DEV; echo rc=$?')
    out = typed('read -rsp "Password: " PASS; echo; printf "%s" "$PASS" | veracrypt -t --stdin --non-interactive --mount $DEV /mnt/vault --filesystem=ext4 --pim=31 --keyfiles=/mnt/usb/keyfile.dat; echo rc=$?; unset PASS',
                PW, 'Password: ')
    r('echo ok > /mnt/vault/t.txt; cat /mnt/vault/t.txt; umount /mnt/vault && veracrypt -t -u $DEV; echo rc=$?')
    r('wipefs $DEV; blkid -p $DEV; echo blkid-rc=$?; fdisk -l $DEV; lsblk -f $DEV')

    note('SECTION 6/FS: filesystem and mount options on a file container')
    r('rm -f /root/fs.vc')
    r('printf "%s" "x-FS-pass-1" | veracrypt -t --stdin --non-interactive --create /root/fs.vc --size=64M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles= --filesystem=ext4 --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"; echo rc=${PIPESTATUS[1]}')
    r('mkdir -p /mnt/fs; printf "%s" "x-FS-pass-1" | veracrypt -t --stdin --non-interactive --mount /root/fs.vc /mnt/fs --pim=12 -k "" ; echo rc=$?; findmnt /mnt/fs; echo hi > /mnt/fs/a; veracrypt -t -u /mnt/fs')
    r('printf "%s" "x-FS-pass-1" | veracrypt -t --stdin --non-interactive --mount /root/fs.vc /mnt/fs --pim=12 -k "" -m ro; echo rc=$?; touch /mnt/fs/b; echo touch-rc=$?; veracrypt -t -u /mnt/fs')
    r('printf "%s" "x-FS-pass-1" | veracrypt -t --stdin --non-interactive --mount /root/fs.vc /mnt/fs --pim=12 -k "" --fs-options=noatime,nodev,nosuid; echo rc=$?; findmnt /mnt/fs -o OPTIONS; veracrypt -t -u /mnt/fs')
    for fsname in ('fat', 'exfat', 'ntfs', 'btrfs', 'xfs', 'ext2', 'ext3'):
        r('rm -f /root/fs2.vc; printf "%%s" "x-FS-pass-1" | veracrypt -t --stdin --non-interactive --create /root/fs2.vc --size=64M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles= --filesystem=%s --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:" | tail -3; echo "create %s rc=${PIPESTATUS[1]}"' % (fsname, fsname))
    r('rm -f /root/fs2.vc')

# ---------------------------------------------------------------- 12: extras (run alone: python3 vmtests.py LOG s12)
if want('s12'):
    note('SECTION 12: hdparm security options, VeraCrypt history files on Linux')
    r('hdparm -h 2>&1 | grep -i -E "security|user-master"; hdparm --security-help 2>&1 | head -40')
    r('printf "%s" "x-extra-pass-1" | veracrypt -t --stdin --non-interactive --create /root/ex.vc --size=20M --volume-type=normal --encryption=AES --hash=Argon2id --pim=12 --keyfiles= --filesystem=none --random-source=/dev/urandom 2>&1 | tr "\\r" "\\n" | grep -av "^Done:"')
    r('mkdir -p /mnt/ex; printf "%s" "x-extra-pass-1" | veracrypt -t --stdin --non-interactive --mount /root/ex.vc /mnt/ex --pim=12 -k ""; echo rc=$?; veracrypt -t -u /mnt/ex')
    out = r('ls -d /root/.VeraCrypt /home/user/.VeraCrypt /root/.config/VeraCrypt 2>&1; echo history-files=$(find / -xdev \\( -iname "Hist*.xml" -o -iname "Configuration.xml" \\) 2>/dev/null | wc -l)')
    check('10 the console version creates no ~/.VeraCrypt directory and no History/Configuration xml', 'history-files=0' in out and out.count('No such file') == 3)
    r('veracrypt -t --help | grep -n -i -A3 "^-C, --change\\|^--new-hash"')
    r('veracrypt -t -l -v; echo rc=$?')

# ---------------------------------------------------------------- cleanup of the harness
note('SUMMARY')
for n, ok in results:
    c.logfile_read.write('%s  %s\n' % ('PASS' if ok else 'FAIL', n))
open(LOG + '.summary', 'w').write('\n'.join('%s  %s' % ('PASS' if ok else 'FAIL', n) for n, ok in results) + '\n')
g.close()
