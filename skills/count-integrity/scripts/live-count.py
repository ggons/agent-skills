#!/usr/bin/env python3
r"""Count PATTERN matches outside comments (C-style: //, /* */, JSX {/* */}).

  PATTERN='useLegacyToast(' EXT='.ts,.tsx' python3 live-count.py src

Limit: the comment regex does not understand strings, so '//' inside a URL literal
hides the rest of that line (false negative). Eyeball lines with URLs or regex
literals; use the parser's comment ranges for exact numbers.
For '#' comment languages set COMMENT='hash'.
Whole names only by default: 'bg-panel' does not match inside 'bg-panel-muted'
(letters, digits, '_' and '-' count as part of a name). WHOLE=0 matches substrings.
EXCLUDE is a regex on the path, e.g. EXCLUDE='\.test\.|/__mocks__/'.
PATTERN is literal text. Set REGEX=1 to pass a Python regex instead.
"""
import os, pathlib, re, sys

pat = os.environ['PATTERN']
exts = tuple(os.environ.get('EXT', '.ts,.tsx,.js,.jsx').split(','))
style = os.environ.get('COMMENT', 'c')
roots = sys.argv[1:] or ['.']
exclude = re.compile(os.environ['EXCLUDE']) if os.environ.get('EXCLUDE') else None
is_regex = os.environ.get('REGEX') == '1'
rx = pat if is_regex else re.escape(pat)
if not is_regex and os.environ.get('WHOLE', '1') != '0':
    if re.match(r'[\w-]', pat[0]):
        rx = r'(?<![\w-])' + rx
    if re.match(r'[\w-]', pat[-1]):
        rx = rx + r'(?![\w-])'

def comment_spans(src):
    if style == 'hash':
        return [m.span() for m in re.finditer(r'#[^\n]*', src)]
    spans = [m.span() for m in re.finditer(r'/\*.*?\*/', src, re.S)]
    spans += [m.span() for m in re.finditer(r'//[^\n]*', src)]
    return spans

live = comment = 0
live_samples, comment_samples = [], []
for root in roots:
    for p in pathlib.Path(root).rglob('*'):
        if not p.is_file() or not p.name.endswith(exts) or 'node_modules' in p.parts \
                or (exclude and exclude.search(str(p))):
            continue
        src = p.read_text(encoding='utf-8', errors='ignore')
        spans = comment_spans(src)
        for m in re.finditer(rx, src):
            where = f'{p}:{src[:m.start()].count(chr(10)) + 1}'
            if any(a <= m.start() < b for a, b in spans):
                comment += 1
                if len(comment_samples) < 5:
                    comment_samples.append(where)
            else:
                live += 1
                if len(live_samples) < 5:
                    live_samples.append(where)

print(f'live     {live}')
print(f'comment  {comment}')
for s in live_samples:
    print('  live e.g.   ', s)
for s in comment_samples:
    print('  comment e.g.', s)
if live + comment == 0:
    hint = ' PATTERN looks like a regex: set REGEX=1.' if not is_regex and re.search(r'[\\()\[\]?*+|^$]', pat) else ''
    print(f'WARNING: 0 matches in total. Check PATTERN, EXT and the path before reporting "none".{hint}')
