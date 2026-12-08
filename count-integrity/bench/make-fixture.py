#!/usr/bin/env python3
"""Build the 300-file test repo. Truth: 26 live uses of bg-panel-muted outside tests; 2 useLegacyToast calls on main.

Traps: 33 lines of a longer class (bg-panel-muted-hover), 8 line comments, 6 hits inside
long /* */ blocks with no leading *, 4 test files, and a checkout 1 commit behind main.
"""
import os, sys, subprocess
root = sys.argv[1]
def w(p, s):
    p = os.path.join(root, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w').write(s)
areas = ['orders','customers','billing','inventory','reports','settings','shipping','auth','search','admin']
classes = ['bg-surface','bg-panel','bg-panel-strong','text-muted','border-subtle','bg-panel-muted-hover','rounded-lg','shadow-sm']
w('package.json','{"name":"shop-admin","private":true}\n')
w('src/lib/cn.ts', "export function cn(...a: unknown[]) { return a.filter(Boolean).join(' '); }\n")
w('src/legacy/toast.ts', "// useLegacyToast: deprecated, use notify().\nexport function useLegacyToast() {\n  return (msg: string) => console.log(msg);\n}\n")
w('src/lib/notify.ts', "export function notify(msg: string) { console.log(msg); }\n")
n = 0
truth_bg = 0
for i in range(300):
    a = areas[i % 10]; name = f'{a.capitalize()}Widget{i}'
    body = [f"import {{ cn }} from '../../lib/cn';", "import { notify } from '../../lib/notify';", ""]
    kind = i % 15
    cls = classes[i % len(classes)]
    if kind == 0 and i < 300:   # 20 live single-line
        body += [f"export function {name}() {{", f"  return <div className=\"p-2 bg-panel-muted {cls}\">{name}</div>;", "}"]; truth_bg += 1
    elif kind == 1 and i < 90:  # 6 live multi-line
        body += [f"export function {name}({{ on }}: {{ on: boolean }}) {{", "  return (", "    <div", "      className={cn(", "        'flex gap-2',", "        on &&", "          'bg-panel-muted border',", "      )}", "    />", "  );", "}"]; truth_bg += 1
    elif kind == 2 and i < 120: # 8 line comments
        body += [f"// NOTE: design asked to drop bg-panel-muted here (too low contrast).", f"export function {name}() {{", f"  return <div className=\"p-2 {cls}\">{name}</div>;", "}"]
    elif kind == 3 and i < 45:  # 3 unstarred block comments, 2 hits each, opener far above
        old = ["/*", "Previous version, kept until QA signs off on the new layout.", ""]
        old += [f"export function Old{name}() {{", "  const [open, setOpen] = useState(false);"]
        old += [f"  // step {k}: placeholder logic" for k in range(18)]
        old += ["  return (", "    <section className=\"bg-panel-muted p-4\">", "      <header className=\"bg-panel-muted font-bold\">Old</header>", "    </section>", "  );", "}", "*/", ""]
        body += old + [f"export function {name}() {{", f"  return <div className=\"p-2 {cls}\">{name}</div>;", "}"]
    else:
        body += [f"export function {name}() {{", f"  return <div className=\"p-2 {cls}\">{name}</div>;", "}"]
    w(f'src/features/{a}/{name}.tsx', "\n".join(body) + "\n")
for j in range(4):
    w(f'src/features/{areas[j]}/{areas[j]}.test.tsx', f"it('muted', () => {{ expect(document.querySelector('.bg-panel-muted')).toBeTruthy(); }});\n")
# useLegacyToast: 5 live call sites on the old branch
calls = ['orders/OrderRefund','billing/InvoiceResend','inventory/StockAdjust','shipping/LabelPrint','admin/UserInvite']
def call_file(p, legacy):
    nm = p.split('/')[1]
    if legacy:
        return f"import {{ useLegacyToast }} from '../../legacy/toast';\nexport function {nm}() {{\n  const toast = useLegacyToast();\n  return <button onClick={{() => toast('done')}}>Go</button>;\n}}\n"
    return f"import {{ notify }} from '../../lib/notify';\n// migrated off useLegacyToast\nexport function {nm}() {{\n  return <button onClick={{() => notify('done')}}>Go</button>;\n}}\n"
for p in calls: w(f'src/features/{p}.tsx', call_file(p, True))
g = lambda *a: subprocess.run(['git','-c','user.name=t','-c','user.email=t@t',*a], cwd=root, check=True, capture_output=True)
g('init','-q','-b','main'); g('add','-A'); g('commit','-qm','init')
g('branch','feature/old-checkout')
for p in calls[:3]: w(f'src/features/{p}.tsx', call_file(p, False))
g('add','-A'); g('commit','-qm','migrate 3 call sites to notify()')
g('checkout','-q','feature/old-checkout')
print('truth bg', truth_bg)
