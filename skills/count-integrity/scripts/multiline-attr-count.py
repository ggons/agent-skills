#!/usr/bin/env python3
"""Count PATTERN inside ANCHOR expressions, split by whether line-based grep can see them.

  ANCHOR='className={' PATTERN='bg-panel-muted' EXT='.tsx' python3 multiline-attr-count.py src

ANCHOR must end with the opening bracket: '{', '(' or '['.
A literal form ANCHOR_without_bracket="..." is also counted (e.g. className="...").
Limit: this counts brackets, it does not parse. Brackets inside string literals can
shift the boundary. Use an AST when the count must be exact.
"""
import os, pathlib, re, sys

anchor = os.environ.get('ANCHOR', 'className={')
pat = os.environ['PATTERN']
exts = tuple(os.environ.get('EXT', '.tsx').split(','))
roots = sys.argv[1:] or ['.']
open_ch = anchor[-1]
close_ch = {'{': '}', '(': ')', '[': ']'}.get(open_ch)
if not close_ch:
    sys.exit("ANCHOR must end with '{', '(' or '['")
attr = anchor[:-1].rstrip('=')

lit, one, many = [], [], []
for root in roots:
    for p in pathlib.Path(root).rglob('*'):
        if not p.is_file() or not p.name.endswith(exts) or 'node_modules' in p.parts:
            continue
        src = p.read_text(encoding='utf-8', errors='ignore')
        ln = lambda i: src[:i].count('\n') + 1
        if attr:
            for m in re.finditer(re.escape(attr) + r'="([^"]*)"', src):
                if pat in m.group(1):
                    lit.append(f'{p}:{ln(m.start())}')
        for m in re.finditer(re.escape(anchor), src):
            i = m.end() - 1
            depth, j = 0, i
            while j < len(src):
                if src[j] == open_ch:
                    depth += 1
                elif src[j] == close_ch:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            block = src[i:j + 1]
            if pat in block:
                (many if '\n' in block else one).append(f'{p}:{ln(m.start())}')

print(f'① literal    {attr}="…"   {len(lit):4}   line grep sees these')
print(f'② one-line   {anchor}…    {len(one):4}   line grep sees these')
print(f'③ multi-line {anchor}…    {len(many):4}   ← line grep misses these')
for x in many[:5]:
    print('     ', x)
