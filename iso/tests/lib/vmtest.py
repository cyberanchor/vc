"""Shared helpers of the VM tests (all of them run inside the test container, with /dev/kvm):
QEMU command-line builders, small file helpers and the pexpect Guest driver for a guest
running the live ISO (root autologin on ttyS0)."""
import hashlib
import os
import re
import shutil
import socket
import sys
import time

import pexpect

W = '/w'                                  # work directory inside the container (prep-iso.sh fills it)
OVMF = '/usr/share/OVMF'
CONSOLE = ' console=ttyS0,115200'         # the only change the tests make to a kernel command line


# ---- files -------------------------------------------------------------------
def make_image(path, mb):
    """(Re)create a sparse raw disk image of MB MiB."""
    if os.path.exists(path):
        os.remove(path)
    with open(path, 'wb') as f:
        f.truncate(mb << 20)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()


def kernel_cmdline(entry='default', extra=''):
    """Kernel command line of a boot menu entry (default | toram | forensic) as written by prep-iso.sh."""
    return open('%s/cmdline.%s' % (W, entry)).read().strip() + CONSOLE + (' ' + extra if extra else '')


# ---- QEMU command lines ----------------------------------------------------------
def base(mem=3072, smp=4, mon=None, machine=None, extra=()):
    a = ['qemu-system-x86_64', '-enable-kvm', '-cpu', 'host', '-smp', str(smp), '-m', str(mem),
         '-display', 'none', '-serial', 'stdio', '-vga', 'std', '-no-reboot']
    if machine:
        a += ['-machine', machine]
    if mon:
        a += ['-monitor', 'unix:%s,server,nowait' % mon]
    return a + list(extra)


def drive(path, id, fmt='raw', ro=False, extra=''):
    return ['-drive', 'file=%s,if=none,id=%s,format=%s%s%s' % (path, id, fmt, ',readonly=on' if ro else '', extra)]


def virtio(path, id, serial, **k):
    return drive(path, id, **k) + ['-device', 'virtio-blk-pci,drive=%s,serial=%s' % (id, serial)]


def nvme(path, id, serial, **k):
    return drive(path, id, **k) + ['-device', 'nvme,drive=%s,serial=%s' % (id, serial)]


def usbbus():
    return ['-device', 'qemu-xhci,id=xhci']


def usb(path, id, serial, boot=None, **k):
    return drive(path, id, **k) + ['-device', 'usb-storage,bus=xhci.0,drive=%s,serial=%s%s' % (id, serial, ',bootindex=%d' % boot if boot is not None else '')]


def ahci():
    return ['-device', 'ahci,id=ahci0']


def sata(path, id, serial, unit, **k):
    return drive(path, id, **k) + ['-device', 'ide-hd,bus=ahci0.%d,drive=%s,serial=%s' % (unit, id, serial)]


def sdcard(path, id, **k):
    return drive(path, id, **k) + ['-device', 'sdhci-pci', '-device', 'sd-card,drive=%s' % id]


def live_cdrom(iso):
    return ['-cdrom', iso, '-boot', 'd']


def live_usb(iso):
    return usbbus() + usb(iso, 'live', 'LIVESTICK1', boot=0, ro=True)


def uefi(vars_copy, secure=False):
    code = OVMF + ('/OVMF_CODE_4M.secboot.fd' if secure else '/OVMF_CODE_4M.fd')
    src = OVMF + ('/OVMF_VARS_4M.ms.fd' if secure else '/OVMF_VARS_4M.fd')
    shutil.copy(src, vars_copy)
    a = ['-drive', 'if=pflash,format=raw,readonly=on,unit=0,file=' + code, '-drive', 'if=pflash,format=raw,unit=1,file=' + vars_copy]
    if secure:
        a = ['-global', 'driver=cfi.pflash01,property=secure,value=on'] + a
    return a


def direct(kernel, initrd, cmdline):
    return ['-kernel', kernel, '-initrd', initrd, '-append', cmdline]


def live_direct(mem=3072, entry='default', mon=None, extra_cmdline=''):
    """The live ISO on a read-only USB stick, booted with the kernel and initrd taken out of it (the usual test boot)."""
    return (base(mem=mem, mon=mon) + direct(W + '/vmlinuz', W + '/initrd.img', kernel_cmdline(entry, extra_cmdline))
            + usbbus() + usb(W + '/iso.iso', 'live', 'LIVESTICK1', ro=True))


# ---- boot menu configs ---------------------------------------------------------
def grub_entries(cfg_text):
    """[(title, kernel-line args)] of a grub.cfg"""
    out = []
    cur = None
    for line in cfg_text.splitlines():
        m = re.match(r'\s*menuentry\s+"([^"]+)"', line)
        if m:
            cur = [m.group(1), None]
            out.append(cur)
            continue
        m = re.match(r'\s*linux\s+(\S+)\s+(.*)$', line)
        if m and cur:
            cur[1] = m.group(2)
    return [(t, a) for t, a in out]


def isolinux_entries(cfg_text):
    """[[label, menu label, append line]] of an isolinux live.cfg"""
    out = []
    cur = None
    for line in cfg_text.splitlines():
        m = re.match(r'\s*label\s+(\S+)', line)
        if m:
            cur = [m.group(1), None, None]
            out.append(cur)
            continue
        m = re.match(r'\s*menu label\s+(.*)$', line)
        if m and cur:
            cur[1] = m.group(1)
        m = re.match(r'\s*append\s+(.*)$', line)
        if m and cur:
            cur[2] = m.group(1)
    return out


# ---- the guest ----------------------------------------------------------------
class Guest:
    """A QEMU guest driven over its serial console. Collects named PASS/FAIL checks.

    Environment, used by the negative controls of run-tests.sh:
      VCTEST_BREAK=NAME       invert the check NAME on purpose
      VCTEST_STOP_AFTER=NAME  print the summary and exit 1 right after the check NAME
    """

    def __init__(self, argv, log, timeout=600):
        self.logpath = log
        self.log = open(log, 'w', buffering=1)
        self.c = pexpect.spawn(argv[0], argv[1:], encoding='utf-8', codec_errors='replace', timeout=timeout)
        self.c.logfile_read = self.log
        self.results = []
        self.mon = None
        for a in argv:                    # monitor socket, if requested
            if a.startswith('unix:') and 'server' in a:
                self.mon = a[5:].split(',')[0]

    # ---- logging / checks -------------------------------------------------
    def _reopen_log(self):
        if self.log.closed:
            self.log = open(self.logpath, 'a')

    def note(self, s):
        self._reopen_log()
        self.log.write('\n#### %s\n' % s)
        self.log.flush()

    def check(self, name, cond, detail=''):
        if os.environ.get('VCTEST_BREAK') == name:      # negative control: deliberately invert one check
            cond = not cond
            detail += ' [DELIBERATELY INVERTED by VCTEST_BREAK]'
        self.results.append((name, bool(cond)))
        self.note('CHECK %s: %s %s' % (name, 'PASS' if cond else 'FAIL', detail))
        if os.environ.get('VCTEST_STOP_AFTER') == name:     # negative controls: stop right after the inverted check
            self.summary()
            self.c.terminate(force=True)
            sys.exit(1)
        return bool(cond)

    def summary(self):
        w = max([len(n) for n, _ in self.results] + [10])
        self._reopen_log()
        txt = '\n'.join('%-*s %s' % (w, n, 'PASS' if ok else 'FAIL') for n, ok in self.results)
        self.log.write('\n#### SUMMARY\n' + txt + '\n')
        self.log.flush()
        print(txt)
        return all(ok for _, ok in self.results)

    # ---- shell ------------------------------------------------------------
    def wait_shell(self, t=900):
        end = time.time() + t
        while time.time() < end:
            self.c.sendline('echo RDY$((40+2))')
            try:
                self.c.expect('RDY42', timeout=6)
                break
            except pexpect.TIMEOUT:
                continue
            except pexpect.EOF:
                raise RuntimeError('guest exited before a shell appeared')
        else:
            raise RuntimeError('no root shell on the serial console within %ss' % t)
        time.sleep(1)
        self.c.sendline("export PS1='VCP> ' TERM=dumb; stty -echo cols 200; bind 'set enable-bracketed-paste off'")
        self.c.expect(r'VCP> $', timeout=60)
        self.c.sendline('echo')
        self.c.expect(r'VCP> $', timeout=60)
        # guard against a false start: the initramfs rescue shell also answers echo
        self.c.sendline('echo PID1=$(cat /proc/1/comm)')
        self.c.expect(r'VCP> $', timeout=30)
        m = re.search(r'PID1=(\S+)', self.c.before)
        pid1 = m.group(1) if m else '?'
        if pid1 != 'systemd':
            self.note('ABORT: PID 1 is %r, not systemd - the system did not boot (initramfs shell?)' % pid1)
            raise RuntimeError('guest is not running the live system (PID 1 = %s)' % pid1)

    def run(self, cmd, t=300):
        self.note('CMD: ' + cmd)
        self.c.sendline(cmd)
        self.c.expect(r'VCP> $', timeout=t)
        return self.c.before

    def rc(self, cmd, t=300):
        """run cmd, return (output, exit code)"""
        out = self.run(cmd + '; echo "RC=$?"', t)
        m = re.findall(r'RC=(\d+)', out)
        return out, (int(m[-1]) if m else -1)

    # ---- QEMU monitor -------------------------------------------------------
    def monitor(self, cmd):
        s = socket.socket(socket.AF_UNIX)
        s.connect(self.mon)
        s.settimeout(5)
        try:
            s.recv(4096)
        except OSError:
            pass
        s.sendall((cmd + '\n').encode())
        time.sleep(0.15)
        try:
            r = s.recv(65536).decode(errors='replace')
        except OSError:
            r = ''
        s.close()
        return r

    # ---- end ----------------------------------------------------------------
    def poweroff(self, t=120):
        self.c.sendline('poweroff')
        try:
            self.c.expect(pexpect.EOF, timeout=t)
            return True
        except pexpect.ExceptionPexpect:
            self.c.terminate(force=True)
            return False

    def close(self):
        ok = self.poweroff()
        self.note('poweroff clean: %s' % ok)
        self.log.close()
        return ok
