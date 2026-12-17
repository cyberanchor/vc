"""Guest: pexpect-over-serial driver for a QEMU guest running the live ISO (root autologin on ttyS0)."""
import pexpect, time, re, os, sys, socket


class Guest:
    def __init__(self, argv, log, timeout=600):
        self.logpath = log
        self.log = open(log, 'w', buffering=1)
        self.c = pexpect.spawn(argv[0], argv[1:], encoding='utf-8', codec_errors='replace', timeout=timeout)
        self.c.logfile_read = self.log
        self.results = []
        self.mon = None
        for i, a in enumerate(argv):          # monitor socket, if requested
            if a.startswith('unix:') and 'server' in a:
                self.mon = a[5:].split(',')[0]

    # ---- logging / checks -------------------------------------------------
    def note(self, s):
        if self.log.closed: self.log = open(self.logpath, 'a')
        self.log.write('\n#### %s\n' % s); self.log.flush()

    def check(self, name, cond, detail=''):
        if os.environ.get('VCTEST_BREAK') == name:      # negative control: deliberately invert one check
            cond = not cond; detail += ' [DELIBERATELY INVERTED by VCTEST_BREAK]'
        self.results.append((name, bool(cond)))
        self.note('CHECK %s: %s %s' % (name, 'PASS' if cond else 'FAIL', detail))
        if os.environ.get('VCTEST_STOP_AFTER') == name:     # negative controls: stop right after the inverted check
            self.summary(); self.c.terminate(force=True); sys.exit(1)
        return bool(cond)

    def summary(self):
        w = max([len(n) for n, _ in self.results] + [10])
        if self.log.closed: self.log = open(self.logpath, 'a')
        txt = '\n'.join('%-*s %s' % (w, n, 'PASS' if ok else 'FAIL') for n, ok in self.results)
        self.log.write('\n#### SUMMARY\n' + txt + '\n'); self.log.flush()
        print(txt)
        return all(ok for _, ok in self.results)

    # ---- shell ------------------------------------------------------------
    def wait_shell(self, t=900):
        end = time.time() + t
        while time.time() < end:
            self.c.sendline('echo RDY$((40+2))')
            try:
                self.c.expect('RDY42', timeout=6); break
            except pexpect.TIMEOUT:
                continue
            except pexpect.EOF:
                raise RuntimeError('guest exited before a shell appeared')
        else:
            raise RuntimeError('no root shell on the serial console within %ss' % t)
        time.sleep(1)
        self.c.sendline("export PS1='VCP> ' TERM=dumb; stty -echo cols 200; bind 'set enable-bracketed-paste off'")
        self.c.expect(r'VCP> $', timeout=60)
        self.c.sendline('echo'); self.c.expect(r'VCP> $', timeout=60)
        # guard against a false start: the initramfs rescue shell also answers echo
        self.c.sendline('echo PID1=$(cat /proc/1/comm)'); self.c.expect(r'VCP> $', timeout=30)
        m = re.search(r'PID1=(\S+)', self.c.before); pid1 = m.group(1) if m else '?'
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

    def expect(self, pat, t=120):
        return self.c.expect(pat, timeout=t)

    # ---- QEMU monitor -------------------------------------------------------
    def monitor(self, cmd):
        s = socket.socket(socket.AF_UNIX); s.connect(self.mon); s.settimeout(5)
        try: s.recv(4096)
        except Exception: pass
        s.sendall((cmd + '\n').encode()); time.sleep(0.15)
        try: r = s.recv(65536).decode(errors='replace')
        except Exception: r = ''
        s.close(); return r

    # ---- end ----------------------------------------------------------------
    def poweroff(self, t=120):
        self.c.sendline('poweroff')
        try:
            self.c.expect(pexpect.EOF, timeout=t); return True
        except Exception:
            self.c.terminate(force=True); return False

    def kill(self):
        self.c.terminate(force=True)
        self.log.close()

    def close(self):
        ok = self.poweroff()
        self.note('poweroff clean: %s' % ok)
        self.log.close()
        return ok
