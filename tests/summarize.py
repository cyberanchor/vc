#!/usr/bin/env python3
"""Turn the raw test logs into the markdown results tables of docs/TESTING.md.
usage: summarize.py LOGDIR > table.md     (reads the '#### SUMMARY' block that every log ends with)"""
import sys, os, re, glob
d = sys.argv[1]
rows = []; detail = []
for f in sorted(glob.glob(os.path.join(d, '*.log'))):
    n = os.path.basename(f)
    if n.startswith('00-'): continue
    t = open(f, errors='replace').read()
    m = t.rfind('#### SUMMARY')
    if m < 0:
        rows.append((n, 'evidence log (no PASS/FAIL checks)' if n.startswith(('03-prep', '07-')) else 'NO SUMMARY (test did not finish)', '', '')); continue
    res = re.findall(r'^(\S.*?)\s+(PASS|FAIL)\s*$', t[m:].split('\n', 1)[1], re.M)
    p = [r for r in res if r[1] == 'PASS']; fl = [r[0] for r in res if r[1] == 'FAIL']
    rows.append((n, '%d PASS' % len(p) + (', %d FAIL' % len(fl) if fl else ''), '; '.join(fl)[:200], str(len(res))))
    detail.append((n, res))
print('| Log file | Result | Failed checks | Checks |')
print('|---|---|---|---|')
for r in rows: print('| %s | %s | %s | %s |' % r)
print()
for n, res in detail:
    print('### %s\n' % n)
    print('| Check | Result |'); print('|---|---|')
    for c, r in res: print('| %s | %s |' % (c, r))
    print()
