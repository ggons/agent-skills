---
name: count-integrity
description: Use BEFORE answering any "how many", "is X still used", "find every/all", or "nothing uses this" question about a codebase, and before reporting any count from grep or search. Plain grep counts silently go wrong — comments (including long /* */ blocks) counted as code, partial names (bg-panel matching bg-panel-muted), wrapped multi-line expressions, a stale branch instead of the base ref, a lint gate that checked zero files, piped output that hides the exit code. Includes a script that counts live code correctly; run it before you answer.
---

# Count integrity: check the count before you claim it

Some work rests on "I found all of them": a defect sweep, a dead-code hunt, sizing a migration, a rename that must hit every site. In that kind of work, a wrong count is not a small error. It becomes the conclusion.

This skill is about **how you count**, not how you write code. Every trap below happened in real audits, most of them more than once. The common thread: **the tool returned a clean-looking number, and nothing warned that it had missed part of the code.**

## Before you report a count: three steps

1. **Count live code, whole names only.** `PATTERN='<text>' EXT='.ts,.tsx' EXCLUDE='\.test\.' python3 scripts/live-count.py <dir>` — it drops comments (including long `/* … */` blocks whose opener is off-screen) and partial names. PATTERN is literal text; for a regex add `REGEX=1`.
2. **If the code wraps attributes or calls over several lines**, also run `scripts/multiline-attr-count.py` (§1).
3. **Reconcile with plain grep.** Explain every difference between `grep` and the live count: comments, longer names, tests. A difference you can't explain means one of the two is wrong. A total of 0 is a result to check, not a finding.

Then report with the template at the end of this file.

## The rules in one screen

| # | Trap | What goes wrong | Fix |
|---|---|---|---|
| 1 | Multi-line expressions | Line-based grep needs both patterns on **one line**, and misses wrapped calls | Count with balanced-bracket scanning or an AST |
| 2 | Comments | Counts include commented-out code and warning comments | Strip comment spans before counting |
| 3 | "File is live" ≠ "line is live" | You fix a line that sits inside a 79-line block comment | Check the **token position**, not the file |
| 4 | Wrong tree | You audit your stale branch and report already-fixed issues | Search the **base ref**, stamp the SHA |
| 5 | Gate checked 0 files | `"$FILES"` became one bogus path, so the linter checked nothing and "passed" | Assert `Checked N files` equals your N |
| 6 | Piped gate output | `\| tail` drops the deciding line; `$?` is `tail`'s exit code | Write the full output to a file; capture the exit code separately |
| 7 | Total ≠ sum of parts | One category has no prefix and drops out of your breakdown | Chase every unexplained difference |
| 8 | Substring hits | `bg-panel-muted` also matches `bg-panel-muted-hover` | Match whole names only |

And three principles that cover the cases this table misses (§9).

---

## 1. Multi-line expressions escape line-based grep

`grep` prints a line only when **that line** matches. If the anchor and the target end up on different lines, the hit vanishes.

```tsx
className={cn(
  'flex flex-col shrink-0',
  'bg-panel-muted border overflow-hidden',
)}
```

```bash
$ grep -n "className=.*bg-panel-muted" Panel.tsx
(no output)
```

The class is right there, and the count says 0. The same happens with any wrapped call: function arguments, JSX props, SQL in template strings, decorator arguments.

**The misses matter most.** In one audit, 66 hits split 47 single-line literals, 3 single-line expressions and 16 multi-line expressions. **Most of those 16 were shared components.** Code with enough conditions to wrap is usually code that many screens reuse. A re-run on a different class gave the same proportions, so the gap is structural, not chance.

> ⚠️ **Don't patch it with a fixed window (`grep -A12`).** The window doesn't know where the expression ends, so it swallows neighbouring siblings and **over-counts**. One audit reported 69 this way; the real number was 14. You trade an under-count for an over-count, and the number is still wrong.

**Fix:** find the end of the expression by matching brackets. Line count stops mattering. Ready-to-run version: [`scripts/multiline-attr-count.py`](scripts/multiline-attr-count.py).

```bash
ANCHOR='className={' PATTERN='bg-panel-muted' EXT='.tsx' python3 scripts/multiline-attr-count.py src
# ① literal  ANCHOR="…"     35   line grep sees these
# ② one-line ANCHOR{…}       2   line grep sees these
# ③ multi-line ANCHOR{…}    12   ← line grep misses these
```

This counts brackets; it does not parse. A `{` or `}` inside a string literal throws off the boundary. When the count must be exact, use the language's AST.

## 2. Grep counts include comments

In the same audit, **5 of 66 hits were comments** (~8%). Reported as-is, that would have been 5 defects that don't exist.

It's not random, and it gets worse in exactly the audits where it matters. In dead-code and defect hunts, the people who found the problem earlier left **comments warning about it**, so the pattern you're looking for appears in comments far more often than usual. The audit topic *is* the comment topic.

In another run, a naive grep found 7 hits. The live count was **0**: all seven were comments.

**Fix:** collect the comment spans first, then count only matches outside them. [`scripts/live-count.py`](scripts/live-count.py):

```bash
PATTERN='legacy-compact' EXT='.tsx,.ts' python3 scripts/live-count.py src
# live     0
# comment  7
#   comment e.g. src/.../RolePanel.tsx:412
```

> ⚠️ **The quick comment regex does not understand strings.** It reads `//` inside `'https://…'` as the start of a line comment and hides the rest of that line. That error goes the other way: a **false negative**, while the problem you're fixing is false positives. Eyeball a sample of lines with URLs or regex literals. For exact numbers, use the parser's comment ranges.

> ⚠️ **Some tools read comments on purpose. Keep the two judgments separate.** For example, Tailwind's content scanner reads raw file text, so a class name written in a comment still produces CSS. So: comments are **out** when you count usage, and **in** when you ask "does this class get generated?" One comment-stripping rule applied to both questions makes one of them wrong.

## 3. "The component renders" and "this line runs" are different claims

You confirm a component is on screen, open the file, and edit the line. The line is inside a 79-line block comment. The component was alive; that line was dead.

**Long comments open off-screen.** The `/*` is 15 lines above your viewport, so looking at the line tells you nothing. "I'd see it if it were commented out" holds only for short comments.

**Fix:** run the comment check from §2 on **the line you are about to edit**, not just on the count. [`scripts/is-live.py`](scripts/is-live.py):

```bash
TARGET='src/components/Dialog.tsx:210' python3 scripts/is-live.py
# src/components/Dialog.tsx:210 → inside comment (lines 197–218)

TARGET='src/types/meta.ts:14' NEEDLE='tableName' python3 scripts/is-live.py
# src/types/meta.ts:14 NEEDLE='tableName' → live code
```

> **Judge by token position, not by line number.** A line's start offset comes before an indented `//`, so a line-level check calls indented comments "live". An earlier version of this script did exactly that, and an automated review caught it. On lines that mix code and a trailing comment, the script refuses to guess and asks for `NEEDLE`.

**Why false positives are the quieter failure:** fix dead code and lint, type check and tests all pass, and the review goes through. **No gate can tell you the line you fixed never runs.**

## 4. Audit the base ref, not your branch

If your branch is several commits behind the base, scanning your working tree reports **things someone else already fixed**. With parallel agents and frequent merges, a branch is stale within hours. Search the ref instead:

```bash
git fetch origin
git grep -n "<pattern>" origin/main -- src
git show origin/main:path/to/file.ts
git log --oneline -3 origin/main -- src/
```

- **Branch-based numbers are only for "the delta of my change".** Any size or count that feeds a decision or a follow-up task comes from the base ref.
- **Stamp counts with the base SHA when you hand them off.** The receiver can check whether their branch is past that SHA and skip re-measuring.
- **"There is none" needs its scope.** In one case, someone searched only `frontend/` of a monorepo and concluded "there's no lockfile". It was at the workspace root. An absence claim depends more on scope than a presence claim does. Say where you looked.
- ⚠️ **`git grep` pathspecs are relative to the current directory; `git show <rev>:<path>` is relative to the repo root.** Run from `frontend/`, `git grep … -- frontend/src` searches `frontend/frontend/src` and **quietly returns 0**. Put side by side, it is easy to fix one prefix, see "no results" from the other, and move on.

> ⚠️ **Report size with three dots.** `git diff origin/main..HEAD` (two dots) also counts the reverse of everything merged into main since you branched. One report said 96 files changed; the real number was 52. Use `git diff --stat origin/main...HEAD`.

## 5. Confirm how many files the gate actually checked

Put a file list in a variable and pass it to a linter. In **zsh**, `"$FILES"` is not split on spaces: the whole string becomes **one path**. That path doesn't exist, so **nothing is checked**.

```bash
# wrong — one argument
FILES="a.tsx b.tsx"; npx biome check "$FILES"
#   Checked 0 files in 2ms.
#   × No files were processed in the specified paths.

# right — an array
FILES=(a.tsx b.tsx); npx biome check "${FILES[@]}"
#   Checked 2 files in 8ms.  Found 7 errors.
```

- **Pass/fail is "Checked N files" where N is the number you meant.** N = 0 means nothing ran.
- The real misreading: **no "Found N errors" line gets read as "0 errors".** The output looks like a normal finish, and the "paths were ignored" notice scrolls away.
- The same goes for any tool that reports what it processed: test runners ("0 tests"), type checkers given an explicit file list, formatters. Find the line that states the count, and read it.

## 6. The way you read gate output can disable the gate

This one is more common than §5. Gate output is long, so `| tail -8` becomes a habit, and the line you need is gone.

**① `tail`/`head` cut out the middle.** The "Checked N files" line sits in the **middle** of the output (line 8 of 19 in the example above). `tail -8` drops it, and you conclude "there's no Checked line".

**② `$?` after a pipe is the last command's exit code.**

```bash
$ (exit 7) | tail -1 ; echo $?                       # → 0
$ ( set -o pipefail; (exit 7) | tail -1; echo $? )   # → 7
```

Put them together and a failed gate prints **no Checked line and exit=0**. It looks like a pass.

```bash
# wrong — middle lines cut, $? belongs to tail
npx biome check "${FILES[@]}" 2>&1 | tail -8; echo "exit=$?"

# right — keep the full output, capture the exit code on its own
npx biome check "${FILES[@]}" > /tmp/gate.txt 2>&1; code=$?
grep -E 'Checked|Found|ignored' /tmp/gate.txt; echo "exit=$code"
```

- Save the full output to a file, then filter. Don't truncate first.
- If you must pipe, turn on `set -o pipefail`.

> The original version of this section was itself wrong: while writing it, the author hit both traps and recorded "the result differs by environment". It didn't; the two outputs were identical from the start. That is the evidence for "this is common".

## 7. When the total doesn't match the breakdown, chase the difference

In one case, linter findings were grouped by rule prefix (`lint/…`, `assist/…`). The breakdown matched the base branch exactly, yet **the totals were 3 vs 4**. The missing one was a **format** violation: format findings carry no rule prefix, so they never appeared in any group.

Its cause: **adding one prop made a JSX line exceed the 120-column limit.** Without chasing that one-item gap, a new violation would have been waved through as "all baseline".

- **A total that doesn't match its parts means your classifier is wrong.** Find the item that falls through.
- **Check tool versions by running them, not by reading the lockfile**, before comparing baselines across machines or worktrees. In one setup, one worktree out of seven had a newer linter than the lockfile pinned. Different rules give different totals, and the comparison means nothing.

## 8. A name is not a substring

`grep bg-panel-muted` also prints every line with `bg-panel-muted-hover`, `bg-panel-muted-strong` or `my-bg-panel-muted`. The same goes for `getUser` inside `getUserById`, or `Button` inside `IconButton`. Design systems and APIs grow by adding suffixes, so the longer names pile up exactly where you search.

In a 300-file test repo, a plain grep for one class returned 73 lines. Whole-name matching alone brought it to 40; removing comments gave the true 26.

**Fix:** decide what counts as part of a name and put a boundary on both ends. For CSS classes, `-` is part of the name; for identifiers it isn't.

```bash
grep -rnE '(^|[^A-Za-z0-9_-])bg-panel-muted([^A-Za-z0-9_-]|$)' src   # CSS class
grep -rnw 'getUser' src                                                # identifier
```

`scripts/live-count.py` matches whole names by default (`WHOLE=0` turns it off).

## 9. Principles

> **Zero findings is a result to verify, not a result to relax about.** If candidates and findings differ wildly (18 candidates → 0 defects), suspect the classifier before you congratulate the code. A script reused on a new case carries the old case's assumptions, and it returns "0" without an error.

> **Counting tools fail in both directions.** False negatives come from a classifier carrying an old premise; false positives come from un-stripped comments. **False positives are quieter**: every gate passes, and nothing says the fix landed in dead code.

> **Open one or two items from every list in the real file.** Every case in this document was invisible in the numbers and obvious once someone opened a sample.

## Reporting a count

When a number leaves your session, ship it with what it takes to trust it:

```
Count: 12 live sites (+7 in comments, excluded)
Base: origin/main @ 4e1a9c0
Scope: src/**/*.{ts,tsx} — tests excluded
Method: scripts/live-count.py PATTERN='useLegacyToast(' EXCLUDE='\.test\.' + multiline-attr-count.py for wrapped calls
Sampled by hand: src/app/Shell.tsx:88, src/features/billing/Invoice.tsx:142 — both confirmed
Not covered: dynamic imports, string-built names
```

Every claim cites a command, a count, or a `file:line`. "Not covered" is not optional: an absence claim without its scope is not a claim.
