"""QEMU command-line builders for the tests (all run inside the vlive-qemu container with /dev/kvm)."""
import re, shutil, subprocess

OVMF = '/usr/share/OVMF'


def base(mem=3072, smp=4, mon=None, machine=None, extra=()):
    a = ['qemu-system-x86_64', '-enable-kvm', '-cpu', 'host', '-smp', str(smp), '-m', str(mem),
         '-display', 'none', '-serial', 'stdio', '-vga', 'std', '-no-reboot']
    if machine: a += ['-machine', machine]
    if mon: a += ['-monitor', 'unix:%s,server,nowait' % mon]
    return a + list(extra)


def drive(path, id, fmt='raw', ro=False, extra=''):
    return ['-drive', 'file=%s,if=none,id=%s,format=%s%s%s' % (path, id, fmt, ',readonly=on' if ro else '', extra)]


def virtio(path, id, serial, **k):  return drive(path, id, **k) + ['-device', 'virtio-blk-pci,drive=%s,serial=%s' % (id, serial)]
def nvme(path, id, serial, **k):    return drive(path, id, **k) + ['-device', 'nvme,drive=%s,serial=%s' % (id, serial)]
def usbbus():                        return ['-device', 'qemu-xhci,id=xhci']
def usb(path, id, serial, boot=None, **k):
    return drive(path, id, **k) + ['-device', 'usb-storage,bus=xhci.0,drive=%s,serial=%s%s' % (id, serial, ',bootindex=%d' % boot if boot is not None else '')]
def ahci():                          return ['-device', 'ahci,id=ahci0']
def sata(path, id, serial, unit, **k):
    return drive(path, id, **k) + ['-device', 'ide-hd,bus=ahci0.%d,drive=%s,serial=%s' % (unit, id, serial)]
def sdcard(path, id, **k):           return drive(path, id, **k) + ['-device', 'sdhci-pci', '-device', 'sd-card,drive=%s' % id]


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


def grub_entries(cfg_text):
    """[(title, [kernel-line args])] of a grub.cfg"""
    out = []; cur = None
    for line in cfg_text.splitlines():
        m = re.match(r'\s*menuentry\s+"([^"]+)"', line)
        if m: cur = [m.group(1), None]; out.append(cur); continue
        m = re.match(r'\s*linux\s+(\S+)\s+(.*)$', line)
        if m and cur: cur[1] = m.group(2)
    return [(t, a) for t, a in out]


def isolinux_entries(cfg_text):
    out = []; cur = None
    for line in cfg_text.splitlines():
        m = re.match(r'\s*label\s+(\S+)', line)
        if m: cur = [m.group(1), None, None]; out.append(cur); continue
        m = re.match(r'\s*menu label\s+(.*)$', line)
        if m and cur: cur[1] = m.group(1)
        m = re.match(r'\s*append\s+(.*)$', line)
        if m and cur: cur[2] = m.group(1)
    return out
