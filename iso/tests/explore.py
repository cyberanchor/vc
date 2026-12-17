#!/usr/bin/env python3
"""Developer tool: boot the ISO (CD or direct kernel), run the commands of a file in the first shell (initramfs or root), print the output.
usage: explore.py cd|direct COMMANDFILE [extra kernel args]     (EXPLORE_DISKS=N attaches N empty 192 MiB virtio disks)"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import pexpect
import vmtest as vm
mode, command_file = sys.argv[1:3]
extra = ' '.join(sys.argv[3:])
if mode == 'cd':
    a = vm.base(mem=2048) + vm.live_cdrom(vm.W + '/test.iso')
else:
    a = vm.live_direct(mem=2048, extra_cmdline=extra)
for i in range(int(os.environ.get('EXPLORE_DISKS', '0'))):
    path = '%s/ex%d.img' % (vm.W, i)
    vm.make_image(path, 192)
    a += vm.virtio(path, 'x%d' % i, 'EXPLORE%02d' % i)
c = pexpect.spawn(a[0], a[1:], encoding='utf-8', codec_errors='replace', timeout=240)
c.logfile_read = sys.stdout
c.expect([r'\(initramfs\) ', r'login: ', r'# $', 'RDYNOW'], timeout=300)
time.sleep(2)
for line in open(command_file).read().splitlines():
    if not line.strip():
        continue
    c.sendline(line)
    time.sleep(1.5)
    try:
        c.expect(r'(\(initramfs\) |# )', timeout=30)
        time.sleep(1)
    except pexpect.ExceptionPexpect:
        pass
c.terminate(force=True)
