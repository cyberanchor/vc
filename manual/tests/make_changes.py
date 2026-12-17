#!/usr/bin/env python3
# MIT License, (c) 2026 cyberanchor. Builds CHANGES.md from CHANGES.tmpl.md, replacing
# {{L:text}} with the line number of the first line in tests/logs/vm-run.log that contains `text`
# (so every "verified" reference points at a real log line), and {{F:file|text}} with the same for another log file.
import re, sys, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
logs = os.path.join(root, 'tests', 'logs')
cache = {}
def lines(name):
    if name not in cache:
        cache[name] = open(os.path.join(logs, name), encoding='utf-8', errors='replace').read().split('\n')
    return cache[name]
def find(name, text):
    for i, l in enumerate(lines(name), 1):
        if text in l:
            return i
    raise SystemExit('log text not found in %s: %r' % (name, text))
tmpl = open(os.path.join(root, 'tests', 'CHANGES.tmpl.md'), encoding='utf-8').read()
def sub_l(m):
    t = m.group(1)
    return 'tests/logs/vm-run.log:%d' % find('vm-run.log', t)
def sub_f(m):
    f, t = m.group(1), m.group(2)
    return 'tests/logs/%s:%d' % (f, find(f, t))
out = re.sub(r'\{\{F:([^|}]+)\|([^}]*)\}\}', sub_f, tmpl)
out = re.sub(r'\{\{L:([^}]*)\}\}', sub_l, out)
open(os.path.join(root, 'CHANGES.md'), 'w', encoding='utf-8').write(out)
print('CHANGES.md written')
