#!/usr/bin/env bash
# On-demand virtual review panel (owner 2026-11-26: start from the lab page button).
#   panel-auto.sh --now    run once; usage limits and the process lock always apply.
# Hourly and usage-reset retry timers are disabled. Merely opening the page never starts a run.
# Cost (owner 11-26 "사용량이 많이 넘어갔는데"): the first run on the default model read ~50M cached tokens in its
# review phase alone, so runs use Sonnet and skip lab changes that do not touch pages.
# A run uses a detached worktree from origin/lab, captures the lab site, runs the Sonnet-only
# workflow, checks and publishes panel results to lab, and sends the existing Telegram summary.
# Owner 2026-11-26: direct lab publication and runtime repair approved. Reviewers only read.
set -u
OPS="$HOME/Babdoduk-ops"
REPO="$HOME/workspaces/Babdoduk"
WT="$HOME/workspaces/Babdoduk-wt"
PY="$OPS/.venv/bin/python"
CLAUDE="$HOME/.local/bin/claude"
STATE="$OPS/.local/panel-auto"
CODE=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
TOKEN_FILE="$HOME/.config/babdoduk/credentials/claude-oauth-token"
mkdir -p "$STATE"
exec 9>"$STATE/run.lock"
flock -n 9 || { echo "panel already running"; exit 0; }
"$PY" "$CODE/scripts/panel/auto_state.py" --state-dir "$STATE" --check || exit 0
[ "${1:-}" = "--now" ] || { echo "on-demand only: use --now"; exit 0; }
today=$(TZ=Asia/Seoul date +%F)
T0=$(date +%s)  # the whole evaluation (screen capture + reviewers) must end within 10 minutes of this moment
BUDGET=600
phase() { "$PY" "$CODE/scripts/panel/auto_state.py" --state-dir "$STATE" --phase "$1" > /dev/null; }
phase starting
trap 'code=$?; [ "$code" -eq 0 ] || phase failed' EXIT

tg() {
  MSG="$1" "$PY" - <<'PY'
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.expanduser("~/Babdoduk-ops/scripts"))
from ggongbab.instagram.telegram_review import credentials
from render_cardnews import send_text
token, chat = credentials(Path(os.path.expanduser("~/Babdoduk-ops/.local")))
if token and chat:
    print(send_text(os.environ["MSG"][:4000], token, chat))
PY
}
fail() {
  phase failed; echo "FAIL: $1"
  # A finished review is paid work: never ask for a new run while its result still sits in the work folder.
  if [ -s "${cap:-/nonexistent}/result.json" ]; then
    tg "⚠️ 가상 평가단의 결과를 올리지 못했어요.
$1

평가는 끝났고 결과는 ${dir:-작업 폴더}에 남아 있어요. 다시 돌리지 말고 Claude에게 '평가 결과 올려줘'라고 말해 주세요."
  else
    tg "⚠️ 가상 평가단 실행이 안 됐어요.
$1

Claude에게 '평가단 다시 돌려줘'라고 말해 주세요."
  fi
  exit 1
}

git -C "$REPO" fetch -q origin || fail "실험 사이트 코드를 확인하지 못했어요."
lab=$(git -C "$REPO" rev-parse origin/lab)

# Preserve earlier worktrees; use a detached snapshot rather than creating a task branch.
name="panel-run-$(TZ=Asia/Seoul date +%Y%m%d-%H%M%S)"
dir="$WT/$name"
git -C "$REPO" worktree add -q --detach "$dir" origin/lab || fail "작업 폴더를 못 만들었어요."
echo "$dir" >> "$STATE/worktrees"
cap="$dir/.local/panel/$name"
cd "$dir"

# The capture reads the deployed lab site, but a lab push is deployed only a minute or two later: a review pressed
# right after a push (13:36 on 2026-11-30) photographed the previous build. Wait for the newest commit's deployment,
# at most two minutes, then say in the report when it was not ready.
echo "== deploy $(date)"
deploy=$("$PY" "$CODE/scripts/panel/deploy_wait.py" --sha "$lab" --repo-dir "$REPO" --timeout 120) || deploy=unknown
echo "deploy: $deploy"

echo "== capture $(date)"
"$PY" scripts/panel/capture.py --out "$cap" > "$STATE/capture.log" 2>&1 || {
  fail "평가할 화면을 준비하지 못했어요."; }

echo "== panel $(date)"
phase working
[ -s "$TOKEN_FILE" ] && export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$TOKEN_FILE")"
# Headless Claude Code stops background work 10 minutes after its last turn; the review runs longer and was
# killed at 22:59 on 2026-11-26 without a result. 0 = wait until the workflow finishes, but never past the 10 minute
# budget below (owner 2026-11-26: "판정을 10분 안에 무조건 끝내는 걸로"; the run is cut off and its finished parts published).
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0
start=$(date +%s)
prompt="밥도둑 가상 평가단 자동 실행입니다. Workflow 도구로 워크플로를 실행하세요: scriptPath=$CODE/scripts/panel/workflow.js, args={\"repo\": \"$dir\", \"capture\": \"$cap\"}. 끝날 때까지 기다린 뒤, 반환값을 고치지 말고 JSON 그대로 Write 도구로 $cap/result.json 에 저장하세요. 다른 파일은 만들거나 고치지 말고, 끝나면 DONE이라고만 답하세요."
left=$(( T0 + BUDGET - $(date +%s) ))
[ "$left" -ge 150 ] || fail "화면 준비에 너무 오래 걸려서(10분 제한) 평가를 시작하지 못했어요."
timeout -k 10 "$left" "$CLAUDE" -p "$prompt" --model sonnet --allowedTools Workflow Write Read Glob Grep --output-format json \
  > "$STATE/claude.json" 2> "$STATE/claude.err"
rc=$?
run=$(find "$HOME/.claude/projects" -path '*/subagents/workflows/wf_*/journal.jsonl' -newermt "@$start" -printf '%T@ %h\n' 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
limited=0
partial=0
if [ ! -s "$cap/result.json" ]; then
  "$PY" "$CODE/scripts/panel/auto_state.py" --result "$STATE/claude.json" --state-dir "$STATE" > /dev/null
  [ "$?" = 75 ] && limited=1
  why="프로그램이 중간에 끝남"
  case "$rc" in 124|137) why="10분 제한" ;; esac
  [ "$limited" = 1 ] && why="사용량 한도"
  # An interrupted run (usage limit, killed process) still has its finished reviews and the critic's first
  # merge in the workflow journal. Publish those, honestly marked as partial, instead of losing a paid run.
  if [ -n "$run" ] && "$PY" "$CODE/scripts/panel/salvage.py" --run "$run" --out "$cap/result.json" \
       --why "$why"; then
    partial=1
  elif [ "$limited" = 1 ]; then
    echo "usage limit reached; wait for the next explicit start request"
    exit 0
  else
    fail "평가가 결과를 남기지 않았어요. 운영 기록을 확인해 주세요."
  fi
fi

echo "== publish $(date)"
phase publishing
"$PY" scripts/panel/publish.py --result "$cap/result.json" --capture "$cap" || fail "결과 정리(publish)가 안 됐어요."
[ -n "$run" ] && "$PY" scripts/panel/live.py export --run "$run"
git add -- data/panel/latest.json data/panel/timeline.json data/panel/shots
git -c user.name=joshualikaist commit -q -m "panel: automatic review of lab ${lab:0:7} ($today)

Agent: Claude" || fail "결과를 저장(commit)하지 못했어요."

echo "== quick checks $(date)"
if ! "$PY" scripts/check_all.py --quick > "$STATE/check.log" 2>&1; then
  fail "빠른 검사에 실패했어요. 결과를 실험 사이트에 올리지 않았어요."
fi
git fetch -q origin || fail "실험 브랜치 확인에 실패했어요."
# Lab moved while the review ran. The result only adds data/panel files, so it is merged on top and published
# either way; discarding a finished paid review is worse than a note. When lab moved by anything but generated
# data, the review saw the build before the change: the report says so (2026-11-30: the owner's own lab push
# during the run made the runner drop a finished review and ask for a second paid run).
moved=""
if ! git merge-base --is-ancestor origin/lab HEAD; then
  others=$(git log --format='%an' HEAD..origin/lab | grep -v '^babdoduk-content-bot$' || true)
  paths=$(git diff --name-only "$lab" origin/lab | grep -v '^data/' || true)
  if [ -n "$others" ] || [ -n "$paths" ]; then moved="$(git rev-parse --short origin/lab)"; fi
  git merge -q --no-edit origin/lab || fail "새 평가 결과를 최신 실험 사이트와 합치지 못했어요(겹치는 파일이 있어요)."
fi
git push -q git@github-motar:joshualikaist/Babdoduk.git HEAD:lab || fail "평가 결과 업로드에 실패했어요."
echo "$lab" > "$STATE/reviewed"
echo "$today" > "$STATE/ran-on"
# After a usage-limit stop, keep the wait: the next press must not start into the same limit.
if [ "$limited" = 1 ]; then
  "$PY" "$CODE/scripts/panel/auto_state.py" --result "$STATE/claude.json" --state-dir "$STATE" > /dev/null
else
  phase complete
fi
check="빠른 검사 통과 · 실험 사이트에 결과를 올렸어요"
[ "$partial" = 1 ] && check="$check"$'\n'"⚠️ 평가가 중간에 멈춰서 일부만 올렸어요(평가자 지적과 비판자 1차 판정까지). 서로 의견·최종 판정은 없어요."
[ -n "$moved" ] && check="$check"$'\n'"⚠️ 평가하는 동안 실험 사이트 코드가 바뀌었어요(${lab:0:7} → $moved). 이 평가는 바뀌기 전 화면을 본 거예요."
case "$deploy" in timeout*|failed*) check="$check"$'\n'"⚠️ 화면을 찍을 때 실험 사이트 배포(${lab:0:7})가 아직 끝나지 않았어요. 이전 배포를 본 평가일 수 있어요." ;; esac
fixnote=""
[ "$partial" = 0 ] && [ "$limited" = 0 ] && [ "${PANEL_AUTOFIX:-1}" = 1 ] && fixnote=$'\n'"작은 지적은 이어서 자동으로 고쳐 볼게요(10~25분)."
msg=$("$PY" - "$dir/data/panel/latest.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
threads = {t["id"]: t for t in d["threads"]}
lines = [f"{i}. {threads[g]['title']} (심각도 {threads[g]['severity']})" for i, g in enumerate(d["top"][:5], 1) if g in threads]
overall = d.get("overall", "")
print((overall[:350] + "…") if len(overall) > 350 else overall)
print("\n가장 중요한 것:\n" + "\n".join(lines))
PY
)
tg "🧐 가상 평가단이 실험 사이트(${lab:0:7})를 봤어요.

$msg

$check$fixnote
https://babdoduk-lab.vercel.app/panel.html"
echo "done: $name"
# Then fix the small accepted findings on a task branch and put them on lab (scripts/panel/autofix.sh, Sonnet).
# Only after a complete review: a partial one has no final verdicts. The run lock stays held meanwhile.
if [ "$partial" = 0 ] && [ "$limited" = 0 ] && [ "${PANEL_AUTOFIX:-1}" = 1 ]; then
  "$CODE/scripts/panel/autofix.sh" "$dir/data/panel/latest.json" || true
fi
