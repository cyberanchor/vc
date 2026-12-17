#!/usr/bin/env python3
"""Prove that the command blocks of README.md are the verified ones.

The manual used to be written as veracrypt-manual.en.html; every command block of it (<pre>) was run in the
QEMU/KVM test bench (see README.md of this directory). When the manual moved into the top-level README.md,
this script compared the two:

  1. every <pre> block of the HTML (tags removed, entities decoded) must appear in README.md as a fenced block with
     exactly the same bytes, in the same order;
  2. every fenced block of README.md that is NOT one of those is a block added while merging the NVMe guide and the
     tools into the manual; they must be exactly the ones listed in ADDED_BLOCKS below (first line of each);
  3. every link of the table of contents resolves to a heading (GitHub anchor rules) and there is no duplicate anchor;
  4. no line of the "Donate" section starts with "|".

usage: check-readme-commands.py [--html FILE | --git REV:PATH] [README.md]
  default HTML source: the file in the last commit that still had it (git show c9df148:manual/veracrypt-manual.en.html)
exit status 0 = everything holds, 1 = a difference was found."""
import html
import re
import subprocess
import sys
import unicodedata

HTML_REV = 'c9df148:manual/veracrypt-manual.en.html'

# First line of every fenced block that is in README.md but not in the HTML (added by the merge, in README order).
ADDED_BLOCKS = [
    'ls -l /dev/disk/by-id/ | grep nvme-         # model_serial -> nvmeXn1',
    'pacman -U https://archive.archlinux.org/packages/l/libnvme/libnvme-1.16.1-2-x86_64.pkg.tar.zst \\',
    'smartctl -a /dev/sdX            # if "Unknown USB bridge": -d sntrealtek | -d sntjmicron | -d sntasmedia',
    'vcnvme list                                  # disks and whether they are in use',
    'vcnvme check nvme0n1',
    '4BEb8AUfSwQbGaHSVnBn2sMkFsYvrA6Eq4UyEf3JtcEZJd9eSm96YiZZwMWunKq6fUZSuAomwY4P835ybppBxi3NRY2ncMY',
]


def html_blocks(text):
    out = []
    for m in re.finditer(r'<pre>(.*?)</pre>', text, re.S):
        out.append(html.unescape(re.sub(r'<[^>]+>', '', m.group(1))))
    return out


def readme_blocks(text):
    """fenced blocks (also inside blockquotes), as the exact text between the fences"""
    blocks, cur = [], None
    for line in text.split('\n'):
        stripped = re.sub(r'^> ?', '', line) if line.startswith('>') else line
        if stripped.startswith('```'):
            if cur is None:
                cur = []
            else:
                blocks.append('\n'.join(cur))
                cur = None
            continue
        if cur is not None:
            cur.append(stripped)
    if cur is not None:
        raise SystemExit('unterminated fenced block in README.md')
    return blocks


def github_slug(heading):
    """github-slugger: lower case, drop everything except letters, marks, numbers, '_', '-' and spaces, spaces -> '-'"""
    text = re.sub(r'`', '', heading)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text).lower()
    keep = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in ' -_' or cat[0] in 'LMN' or cat == 'Pc':
            keep.append(ch)
    return ''.join(keep).replace(' ', '-')


def headings(text):
    out, in_fence = [], False
    for line in text.split('\n'):
        if line.startswith('```'):
            in_fence = not in_fence
        elif not in_fence:
            m = re.match(r'#{1,6} (.+)$', line)
            if m:
                out.append(m.group(1).strip())
    return out


def main():
    args = sys.argv[1:]
    src = HTML_REV
    readme = 'README.md'
    use_git = True
    while args:
        a = args.pop(0)
        if a == '--html':
            src, use_git = args.pop(0), False
        elif a == '--git':
            src, use_git = args.pop(0), True
        else:
            readme = a
    if use_git:
        html_text = subprocess.run(['git', 'show', src], check=True, capture_output=True, text=True).stdout
    else:
        html_text = open(src, encoding='utf-8').read()
    md_text = open(readme, encoding='utf-8').read()
    failed = False

    hb, mb = html_blocks(html_text), readme_blocks(md_text)
    print('HTML <pre> blocks: %d, README fenced blocks: %d' % (len(hb), len(mb)))
    pos = 0
    matched = set()
    for i, block in enumerate(hb):
        j = pos
        while j < len(mb) and mb[j] != block:
            j += 1
        first = block.split('\n')[0][:70]
        if j == len(mb):
            print('MISSING  html block %3d: %s' % (i, first))
            failed = True
            continue
        matched.add(j)
        pos = j + 1
        print('identical html block %3d = README block %3d  (%d bytes) %s' % (i, j, len(block.encode()), first))
    added = [mb[j].split('\n')[0] for j in range(len(mb)) if j not in matched]
    print('\nREADME blocks that are not in the HTML (added by the merge): %d' % len(added))
    for a in added:
        print('  added: %s' % a[:90])
    if added != ADDED_BLOCKS:
        print('UNEXPECTED set of added blocks; expected %d:' % len(ADDED_BLOCKS))
        for a in ADDED_BLOCKS:
            print('  expected: %s' % a[:90])
        failed = True

    hs = headings(md_text)
    seen, slugs = {}, set()
    for h in hs:
        s = github_slug(h)
        n = seen.get(s, 0)
        seen[s] = n + 1
        slugs.add(s if n == 0 else '%s-%d' % (s, n))
    dup = [s for s, n in seen.items() if n > 1]
    links = re.findall(r'\]\(#([^)]+)\)', md_text)
    bad = [a for a in links if a not in slugs]
    print('\nheadings: %d, in-page links: %d, broken: %d, duplicate anchors: %s' % (len(hs), len(links), len(bad), dup or 'none'))
    for a in bad:
        print('BROKEN anchor: #%s' % a)
    failed = failed or bool(bad) or bool(dup)

    donate = md_text.split('\n## Donate\n', 1)[1].split('\n## License\n', 1)[0]
    pipes = [l for l in donate.split('\n') if l.startswith('|')]
    print('Donate section: %d lines starting with "|"' % len(pipes))
    failed = failed or bool(pipes)

    print('\nRESULT', 'FAIL' if failed else 'OK: all %d HTML blocks are byte-identical in README.md, %d blocks were added by the merge' % (len(hb), len(added)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
