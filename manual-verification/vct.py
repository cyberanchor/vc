import pexpect, sys, time
class Guest:
    def __init__(self, argv, log, timeout=600):
        self.log = open(log, 'w', buffering=1)
        self.c = pexpect.spawn(argv[0], argv[1:], encoding='utf-8', codec_errors='replace', timeout=timeout)
        self.c.logfile_read = self.log
    def login(self, t=420):
        for i in range(30):
            self.c.expect(r'login: ', timeout=t)
            self.c.sendline('user'); self.c.expect('Password: '); self.c.sendline('live')
            k=self.c.expect([r'\$ ', 'Login incorrect'], timeout=60)
            if k==0: break
            time.sleep(6)   # live-config may still be creating the user
        self.c.sendline("export PS1='VCP> '; export TERM=dumb; bind 'set enable-bracketed-paste off'; stty -echo cols 200")
        self.c.expect(r'VCP> $')
    def run(self, cmd, t=300):
        self.c.sendline(cmd)
        self.c.expect(r'VCP> $', timeout=t)
        return self.c.before
    def close(self):
        self.c.sendline('sudo poweroff'); 
        try: self.c.expect(pexpect.EOF, timeout=60)
        except Exception: self.c.terminate(force=True)
        self.log.close()
