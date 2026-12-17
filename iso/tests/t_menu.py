#!/usr/bin/env python3
"""Boot menu: exactly three entries (config + screenshot), and a REAL selection of entry 3 with the keyboard.
usage: t_menu.py MODE LOG SHOTDIR     MODE = bios-cd | uefi      (uses /w/test.iso: only console=ttyS0 appended)"""
import sys, os, re, time, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import vct, qlib
from PIL import Image
mode, log, shots = sys.argv[1:4]
entry = int(sys.argv[4]) if len(sys.argv) > 4 else 3      # which menu entry to select with the keyboard (1-3)
tag = '%s-entry%d' % (mode, entry)
W = '/w'; os.makedirs(shots, exist_ok=True)
D = W + '/menudisk-%s.img' % tag; os.system('rm -f %s; truncate -s 64M %s' % (D, D))
# --- static check of the shipped configs (unmodified ISO files) ---
ge = qlib.grub_entries(open(W + '/grub.cfg').read())
ie = qlib.isolinux_entries(open(W + '/live.cfg').read())
mon = W + '/mon-menu-%s.sock' % tag
a = qlib.base(mon=mon)
a += qlib.uefi(W + '/vars-menu-%s.fd' % tag) if mode == 'uefi' else []
a += qlib.live_cdrom(W + '/test.iso') + qlib.virtio(D, 'd0', 'MENUDISK01')
g = vct.Guest(a, log)
g.check('grub.cfg-has-exactly-3-entries', len(ge) == 3, str([t for t, _ in ge]))
g.check('grub-entry-titles', [t for t, _ in ge] == ['VCNVME Live (default)', 'VCNVME Live - load to RAM (toram)', 'VCNVME Live - forensic: all disks read-only'])
g.check('isolinux-live.cfg-has-exactly-3-entries', len(ie) == 3, str([x[1] for x in ie]))
g.check('only-entry-3-is-forensic', ['vcforensic' in (x[2] or '') for x in ie] == [False, False, True] and ['vcforensic' in (t[1] or '') for t in ge] == [False, False, True])
g.check('only-entry-2-is-toram', [' toram' in (x[2] or '') for x in ie] == [False, True, False])
g.check('all-entries-name-the-live-medium', all('live-media=/dev/disk/by-label/VCNVME_LIVE' in (x[2] or '') for x in ie) and all('live-media=/dev/disk/by-label/VCNVME_LIVE' in (t[1] or '') for t in ge))
g.check('timeouts-about-3s', 'set timeout=3' in open(W + '/grub.cfg').read() and re.search(r'^timeout 30', open(W + '/isolinux.cfg').read(), re.M) is not None)
g.check('quiet-low-loglevel-no-splash', all(' quiet' in (x[2] or '') and 'loglevel=3' in (x[2] or '') and 'splash' not in (x[2] or '') for x in ie))
def shot(name):
    p = '%s/%s-%s.ppm' % (shots, tag, name)
    g.monitor('screendump ' + p); time.sleep(0.2)
    im = Image.open(p); im.save(p[:-4] + '.png'); os.remove(p)
    return im
def text_pixels(im):
    px = im.convert('L').getdata(); return sum(1 for v in px if v > 120)
def menu_drawn(im):
    # UEFI: GRUB draws a bordered box (a long bright horizontal line); OVMF's own screens have none.
    # BIOS: isolinux has no frame, bright text pixels are enough (the PXE/SeaBIOS screens are plain text).
    if mode == 'uefi':
        w, h = im.size; g = im.convert('L').tobytes()
        return any(sum(1 for v in g[y * w:(y + 1) * w] if v > 120) > 600 for y in range(60, h - 60))
    return text_pixels(im) > 400
# wait for the menu to be drawn; press the arrow keys IMMEDIATELY (the countdown is only 3 s; any key stops it)
t0 = time.time(); menu = None
while time.time() - t0 < 60:
    time.sleep(0.2)
    im = shot('probe')
    if menu_drawn(im):
        menu = im; break
g.check('menu-visible-on-screen', menu is not None)
for _ in range(entry - 1):
    g.monitor('sendkey down'); time.sleep(0.2)
if menu:
    os.replace('%s/%s-probe.png' % (shots, tag), '%s/%s-menu.png' % (shots, tag))
im = shot('selected%d' % entry)
g.monitor('sendkey ret')
g.wait_shell(900)
out = g.run('cat /proc/cmdline')
if entry == 3:
    g.check('keyboard-selection-booted-entry-3-forensic', 'vcforensic' in out, out.strip()[-120:])
    out = g.run('blockdev --getro /dev/disk/by-id/virtio-MENUDISK01')
    g.check('forensic-entry-sets-ro-on-attached-disk', out.strip().splitlines()[0].strip() == '1', out.strip()[:100])
elif entry == 2:
    g.check('keyboard-selection-booted-entry-2-toram', ' toram' in out and 'vcforensic' not in out, out.strip()[-120:])
    out = g.run('findmnt -no FSTYPE,SOURCE /run/live/medium; ls /run/live/medium/live | head -3; blockdev --getro /dev/disk/by-id/virtio-MENUDISK01')
    g.check('toram-medium-copied-to-ram', 'tmpfs' in out and 'filesystem.squashfs' in out and out.strip().splitlines()[-1].strip() == '0', out.strip()[:200])
else:
    g.check('keyboard-selection-booted-entry-1-default', 'vcforensic' not in out and ' toram' not in out, out.strip()[-120:])
g.close(); sys.exit(0 if g.summary() else 1)
