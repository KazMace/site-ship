#!/usr/bin/env bash
# run.sh <results-folder> <runs-per-arm>   Every task, with and without the skill, in fresh headless Claude Code sessions.
# MODEL (default sonnet), JOBS at once (default 6), ARMS (default "with without"). Your own user settings, skills and hooks are left out of both arms.
set -uo pipefail
K="$(cd "$(dirname "$0")" && pwd)"; OUT="${1:?results folder}"; N="${2:-3}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
one() { # arm task run
  local arm=$1 task=$2 n=$3 name="$2-$1-$3" site prompt d s
  site="$(python3 -c 'import json,sys;print(next(t["site"] for t in json.load(open(sys.argv[1]))["tasks"] if t["name"]==sys.argv[2]))' "$K/tasks.json" "$task")"
  prompt="$(python3 -c 'import json,sys;print(next(t["prompt"] for t in json.load(open(sys.argv[1]))["tasks"] if t["name"]==sys.argv[2]))' "$K/tasks.json" "$task")"
  d="$OUT/$name"; [ ! -e "$d" ] || { echo "$d exists already" >&2; return 1; }
  cp -R "$K/fixtures/$site" "$d"
  if [ "$arm" = with ]; then mkdir -p "$d/.claude/skills"; cp -R "$K/../skills/site-ship" "$d/.claude/skills/"; prompt="/site-ship $prompt"; fi
  s=$(date +%s)
  (cd "$d" && printf '%s' "$prompt" | SNAP_DIR="$d-snaps" timeout 1500 claude -p --model "${MODEL:-sonnet}" --verbose --output-format stream-json \
    --permission-mode acceptEdits --setting-sources project,local --no-session-persistence --max-budget-usd 5 \
    --allowedTools "Bash,Read,Edit,Write,Glob,Grep,Agent,Skill") > "$OUT/$name.jsonl" 2> "$OUT/$name.err"
  echo "$name exit $? secs $(($(date +%s) - s))" >> "$OUT/exits.txt"
  python3 "$K/grade.py" "$site" "$d" > "$OUT/$name.grade.json"
}
export -f one; export K OUT MODEL
for n in $(seq 1 "$N"); do for t in $(python3 -c 'import json,sys;print(*[t["name"] for t in json.load(open(sys.argv[1]))["tasks"]])' "$K/tasks.json"); do for a in ${ARMS:-with without}; do echo "$a $t $n"; done; done; done |
  xargs -P "${JOBS:-6}" -L1 bash -c 'one "$@"' _
python3 "$K/summary.py" "$OUT"
