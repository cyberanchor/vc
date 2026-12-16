#!/usr/bin/env python3
"""VM command daemon (MIT). Boots the live ISO in QEMU/KVM (direct kernel boot, serial console),
logs in as user/live, becomes root and then executes shell commands dropped as /t/q/N.cmd,
writing the raw output to /t/q/N.out. Interactive prompts are handled by vcrun() in vmtests.py instead;
this daemon is only used for exploration (help output, option checks)."""
import sys, os, time, glob, pexpect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vct

def argv():
    a = ['qemu-system-x86_64','-enable-kvm','-cpu','host','-smp','4','-m','3072','-nographic','-no-reboot',
         '-kernel','/w/vmlinuz','-initrd','/w/initrd.img',
         '-append','boot=live components console=ttyS0,115200 locales=en_US.UTF-8 keyboard-layouts=us',
         '-device','qemu-xhci,id=xhci',
         '-drive','if=none,id=live,file=/iso.iso,format=raw,readonly=on','-device','usb-storage,bus=xhci.0,drive=live,serial=LIVESTICK1',
         '-device','ich9-ahci,id=ahci']
    for i,(f,ser) in enumerate([('/w/disk1.img','VCSATA1'),('/w/disk2.img','VCSATA2'),('/w/disk3.img','VCSATA3')]):
        a += ['-drive','file=%s,if=none,id=sd%d,format=raw'%(f,i),'-device','ide-hd,bus=ahci.%d,drive=sd%d,serial=%s'%(i,i,ser)]
    a += ['-drive','file=/w/nvme.img,if=none,id=nv0,format=raw','-device','nvme,serial=VCNVME01,drive=nv0']
    return a

if __name__ == '__main__':
    qdir = '/t/q'; os.makedirs(qdir, exist_ok=True)
    g = vct.Guest(argv(), '/t/logs/vmd-console.log')
    g.login()
    g.c.sendline('sudo -i'); time.sleep(2)
    g.c.sendline("export PS1='VCP> '; export TERM=dumb; stty -echo cols 200"); g.c.expect(r'VCP> $')
    open(qdir+'/READY','w').write('1')
    while not os.path.exists(qdir+'/STOP'):
        for f in sorted(glob.glob(qdir+'/*.cmd')):
            cmd = open(f).read()
            import base64
            b = base64.b64encode(cmd.encode()).decode()
            out = g.run('echo %s | base64 -d > /tmp/c.sh; bash /tmp/c.sh 2>&1' % b, 3000)
            open(f[:-4]+'.out','w').write(out)
            os.rename(f, f+'.done')
        time.sleep(1)
    g.close()
