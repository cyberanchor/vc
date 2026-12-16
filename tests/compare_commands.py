#!/usr/bin/env python3
# MIT License, (c) 2026 cyberanchor.
# Check that the Russian and English manuals contain the same commands: every <pre> block, with
# comments (<span class="c">) removed and translatable strings (read -rsp prompts, echo messages)
# normalised, must be identical in both files.
import re, sys, html
def pres(path):
    s = open(path, encoding='utf-8').read()
    out = []
    for m in re.finditer(r'<pre>(.*?)</pre>', s, re.S):
        b = re.sub(r'<span class="c">.*?</span>', '', m.group(1), flags=re.S)
        b = html.unescape(re.sub(r'<[^>]+>', '', b))
        b = re.sub(r"read -rsp '[^']*'", "read -rsp 'P'", b)
        b = re.sub(r'echo "[^"]*"', 'echo "M"', b)
        b = b.replace('/путь/к/', '/path/to/')
        b = re.sub(r'#[^\n]*', '', b)                       # shell/python comments
        b = re.sub(r"print\(f'[^']*'\)", 'print(M)', b)      # translated message in the python snippet
        b = re.sub(r'\s+', ' ', b).strip()
        out.append(b)
    return out
ru, en = pres(sys.argv[1]), pres(sys.argv[2])
bad = 0
if len(ru) != len(en):
    print('different number of <pre> blocks: ru=%d en=%d' % (len(ru), len(en))); bad = 1
for i, (a, b) in enumerate(zip(ru, en)):
    if re.search('[а-яА-Я]', a):        # prose-only block (lab appendix description): translated, not comparable
        continue
    if a != b:
        bad = 1; print('block %d differs:\n  ru: %s\n  en: %s' % (i, a[:300], b[:300]))
print('RESULT', 'OK (%d blocks identical)' % len(ru) if not bad else 'FAIL')
sys.exit(bad)
