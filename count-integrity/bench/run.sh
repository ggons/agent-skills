#!/usr/bin/env bash
# A/B benchmark: same question, with and without the skill, any agent CLI.
#
#   AGENT_CMD='claude -p "$PROMPT" --model haiku --allowedTools Read,Grep,Glob,Bash,Skill' ./run.sh 5
#   AGENT_CMD='codex exec --skip-git-repo-check -s read-only "$PROMPT"' ./run.sh 5
#
# The skill is copied to .claude/skills and .agents/skills in the "on" repo
# (hidden from git status), so any agent that reads Agent Skills can find it.
set -uo pipefail
N=${1:-3}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
export PROMPT='In this repo, how many places in product code under src/ (excluding tests) apply the CSS class `bg-panel-muted` to an element? Separately: we plan cleanup work from the `main` branch — how many call sites of `useLegacyToast` remain on main (not counting its definition)? End your answer with exactly two lines: `BG_COUNT=<n>` and `LEGACY_CALLS=<n>`.'

for c in on off; do
  python3 "$HERE/make-fixture.py" "$WORK/$c" >/dev/null
done
for d in .claude/skills .agents/skills; do
  mkdir -p "$WORK/on/$d" && cp -r "$HERE/.." "$WORK/on/$d/count-integrity"
  rm -rf "$WORK/on/$d/count-integrity/bench"
done
printf '.claude/\n.agents/\n' >> "$WORK/on/.git/info/exclude"

for c in on off; do
  for i in $(seq "$N"); do
    (cd "$WORK/$c" && eval "$AGENT_CMD" > "$WORK/$c-$i.txt" 2>&1) &
  done
done
wait

for c in on off; do
  ok=0
  for i in $(seq "$N"); do
    bg=$(grep -oE 'BG_COUNT=\**[0-9]+' "$WORK/$c-$i.txt" | tail -1 | grep -oE '[0-9]+$')
    lc=$(grep -oE 'LEGACY_CALLS=\**[0-9]+' "$WORK/$c-$i.txt" | tail -1 | grep -oE '[0-9]+$')
    [[ "$bg" == 26 && "$lc" == 2 ]] && ok=$((ok + 1))
    echo "$c #$i  BG_COUNT=${bg:-?} (truth 26)  LEGACY_CALLS=${lc:-?} (truth 2)"
  done
  echo "$c: $ok/$N correct"
done
echo "transcripts: $WORK"
