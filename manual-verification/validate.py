#!/usr/bin/env python3
# MIT License, (c) 2026 cyberanchor.
# Validate the manual pages: strict HTML5 parse (html5lib), tag balance via html.parser,
# duplicate ids, broken internal anchors, and `tidy -e` if available.
import sys, re, collections, subprocess
from html.parser import HTMLParser
import html5lib

VOID = {'meta','br','hr','img','input','link'}
class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.stack=[]; s.ids=[]; s.hrefs=[]; s.err=[]
    def handle_starttag(s, tag, attrs):
        d=dict(attrs)
        if 'id' in d: s.ids.append(d['id'])
        if tag=='a' and d.get('href','').startswith('#'): s.hrefs.append(d['href'][1:])
        if tag not in VOID: s.stack.append((tag, s.getpos()))
    def handle_endtag(s, tag):
        if tag in VOID: return
        if not s.stack or s.stack[-1][0]!=tag:
            s.err.append('unbalanced </%s> at %s (open: %s)'%(tag, s.getpos(), s.stack[-1] if s.stack else None))
            for i in range(len(s.stack)-1,-1,-1):
                if s.stack[i][0]==tag:
                    del s.stack[i:]; break
        else:
            s.stack.pop()

rc=0
for f in sys.argv[1:]:
    src=open(f,encoding='utf-8').read()
    print('==', f, len(src), 'bytes')
    parser=html5lib.HTMLParser(strict=True)
    try:
        parser.parse(src); print('html5lib strict: OK')
    except Exception as e:
        print('html5lib strict: FAIL', e); rc=1
    p=P(); p.feed(src); p.close()
    for e in p.err: print('tag balance:', e); rc=1
    if p.stack: print('unclosed:', p.stack[:5]); rc=1
    dup=[k for k,v in collections.Counter(p.ids).items() if v>1]
    if dup: print('duplicate ids:', dup); rc=1
    bad=[h for h in p.hrefs if h not in p.ids]
    if bad: print('broken anchors:', bad); rc=1
    print('ids: %d, internal links: %d, broken: %d'%(len(p.ids), len(p.hrefs), len(bad)))
    t=subprocess.run(['tidy','-e','-q','-utf8',f],capture_output=True,text=True)
    out=[l for l in t.stderr.splitlines() if 'Error' in l]
    print('tidy errors:', len(out)); [print('  ',l) for l in out[:10]]
    if out: rc=1
print('RESULT', 'OK' if rc==0 else 'FAIL'); sys.exit(rc)
