# agent-skills

Skills for AI coding agents, taken from months of daily use on a production front-end codebase. They use the open Agent Skills format (a folder with a `SKILL.md`), so they are not tied to one vendor.

| Skill | What it does |
|---|---|
| [`count-integrity`](skills/count-integrity/SKILL.md) | Makes an agent check a number before it reports it: "47 call sites", "nothing uses this", "lint passed", "12 files left to migrate". It covers the ways grep-style counts go silently wrong — comments counted as code, partial names, wrapped multi-line expressions, a stale branch instead of the base ref, a gate that checked zero files, piped output that swallows the exit code. Ships with a script that counts live code correctly. |

## Does it help? Measured

Same question, 300-file test repo, run with and without the skill. The repo hides the usual traps: a longer class name that contains the one asked about, line comments, long `/* … */` blocks with no `*` on each line, test files, and a checkout one commit behind `main`. Truth is 26 and 2.

| Agent | Without the skill | With the skill | Cost per run (without → with) |
|---|---|---|---|
| Claude Haiku 4.5 (Claude Code) | **0/5** correct — answers 32 every time | **6/6** correct | $0.006 → $0.013 |
| Claude Sonnet (Claude Code) | 3/3 | 3/3 | $0.13 → $0.14 |
| OpenAI model via Codex CLI | 3/3 | 3/3 (earlier skill version) | not reported |

What this says, honestly:

- **Large models already avoid these traps when you ask them to count, and asking is all it takes.** For them the skill adds a little cost (5–20%) and no accuracy in this test.
- **Small, fast models don't.** Without the skill, Haiku counted 6 lines inside a commented-out block as live code, every time. With it, Haiku ran the script and matched the large models at about a tenth of their cost.
- The skill only helps when the agent actually loads it. An earlier description loaded it in 2 runs out of 5; the current one, written around the questions people actually ask ("how many", "is X still used"), loaded it 6 times out of 6.

Reproduce it with any agent CLI: [`skills/count-integrity/bench/`](skills/count-integrity/bench/run.sh).

```bash
AGENT_CMD='claude -p "$PROMPT" --model haiku --allowedTools Read,Grep,Glob,Bash,Skill' skills/count-integrity/bench/run.sh 5
AGENT_CMD='codex exec --skip-git-repo-check -s read-only "$PROMPT"' skills/count-integrity/bench/run.sh 5
```

## Install

**Claude Code** — one line, inside a session:

```
/plugin install count-integrity --marketplace ggons/agent-skills
```

Or from your shell:

```bash
claude plugin marketplace add ggons/agent-skills && claude plugin install count-integrity@ggons-agent-skills
```

**Codex CLI and other agents that read `SKILL.md`** — copy the folder into the project's skills directory:

```bash
git clone --depth 1 https://github.com/ggons/agent-skills /tmp/agent-skills && mkdir -p .agents/skills && cp -r /tmp/agent-skills/skills/count-integrity .agents/skills/
```

For Claude Code without plugins, copy the same folder to `~/.claude/skills/` (every project) or `.claude/skills/` (one project).

Tested with Claude Code and Codex CLI. The agent loads the skill when its description matches the task; in Claude Code you can also call it by name.

The scripts need only Python 3 and work without any agent:

```bash
S=skills/count-integrity/scripts
PATTERN='bg-panel-muted' EXT='.tsx' EXCLUDE='\.test\.' python3 $S/live-count.py src
ANCHOR='className={' PATTERN='bg-panel-muted' EXT='.tsx' python3 $S/multiline-attr-count.py src
TARGET='src/components/Dialog.tsx:210' python3 $S/is-live.py
```

## Why this one

Agents are good at searching and bad at saying what their search couldn't see. "I found 47 usages" sounds final. Wrapped expressions, commented-out code, a branch three days behind, or a lint command that quietly checked zero files can make that number wrong, and nothing warns you.

Each trap in the skill happened in real audits, most more than once, and each section says what it cost. The examples are TypeScript/JSX. The traps — line-based matching, comments, partial names, stale refs, shell quoting, piped exit codes — apply to any language.

## License

MIT
