#!/usr/bin/env python3
"""Is the line (or one token on it) you are about to edit inside a comment?

  TARGET='src/components/Dialog.tsx:210' python3 is-live.py
  TARGET='src/types/meta.ts:14' NEEDLE='tableName' python3 is-live.py

Judges by token position, not by line start, so indented comments are caught.
Lines that mix code and a comment are not guessed: set NEEDLE to the token you edit.
Same string-literal limit as live-count.py.
"""
import os, pathlib, re

target = os.environ['TARGET']
path, lineno = target.rsplit(':', 1)
lineno = int(lineno)
needle = os.environ.get('NEEDLE', '')
src = pathlib.Path(path).read_text(encoding='utf-8', errors='ignore')
lines = src.splitlines()
start = sum(len(l) + 1 for l in lines[:lineno - 1])
line = lines[lineno - 1]

spans = [m.span() for m in re.finditer(r'/\*.*?\*/', src, re.S)]
spans += [m.span() for m in re.finditer(r'//[^\n]*', src)]
span_of = lambda o: next(((a, b) for a, b in spans if a <= o < b), None)
row = lambda o: src[:o].count('\n') + 1

if needle:
    col = line.find(needle)
    if col < 0:
        raise SystemExit(f'{target}: NEEDLE {needle!r} is not on that line')
    hit = span_of(start + col)
    print(f'{target} NEEDLE={needle!r} → '
          + (f'inside comment (lines {row(hit[0])}–{row(hit[1])})' if hit else 'live code'))
    raise SystemExit(0)

# braces of a JSX comment {/* */} count as part of the comment syntax
code = [start + i for i, c in enumerate(line) if not c.isspace() and c not in '{}']
if not code:
    print(f'{target} → blank or braces only'); raise SystemExit(0)
hits = [span_of(o) for o in code]
if all(hits):
    a, b = next(x for x in hits if x)
    where = '' if row(a) == row(b) == lineno else f' (lines {row(a)}–{row(b)})'
    print(f'{target} → inside comment{where}')
elif any(hits):
    a, b = next(x for x in hits if x)
    print(f'{target} → mixed code and comment (lines {row(a)}–{row(b)}). '
          'Set NEEDLE to the token you are editing and run again')
else:
    print(f'{target} → live code')
