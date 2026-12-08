#!/usr/bin/env bash
# After a finished panel review, fix its small accepted findings and put them on lab (owner 2026-12-09:
# "평가단 실행하면 너한테 바로 ... 실행하게", "토큰 최적화해, 오퍼스까지 안 써도 돼").
#
#   scripts/panel/autofix.sh <path to data/panel/latest.json>
#
# Sonnet at medium effort edits a fresh task branch from origin/lab; it sees only the accepted findings (title, page,
# suggested fix, critic's decision), never the whole review. It does not commit or push. This script then checks the
# change itself: no protected or generated path, at most MAX_LINES changed lines, the shared chrome synced, the quick
# gate and the site UI check green. Only then it commits (Agent: Claude), puts it on lab with the runner's key and
# tells the owner on Telegram what was fixed and what was left for them. Anything else leaves the branch for Claude
# and says so. Findings that need an owner decision (layout moves, new features, deletions, wording the owner set)
# are skipped by instruction and listed as questions.
set -u
OPS="$HOME/Babdoduk-ops"
REPO="$HOME/workspaces/Babdoduk"
WT="$HOME/workspaces/Babdoduk-wt"
PY="$OPS/.venv/bin/python"
CLAUDE="${PANEL_AUTOFIX_CLAUDE:-$HOME/.local/bin/claude}"   # overridable for the synthetic test
STATE="$OPS/.local/panel-auto"
TOKEN_FILE="$HOME/.config/babdoduk/credentials/claude-oauth-token"
REMOTE="git@github-motar:joshualikaist/Babdoduk.git"
MAX_ITEMS=4
MAX_LINES=400
FIX_SECONDS=1200
review="${1:?usage: autofix.sh <latest.json>}"
log="$STATE/autofix.log"
[ "${PANEL_AUTOFIX_DRY:-0}" = 1 ] || exec >>"$log" 2>&1
echo "== autofix $(date)"

tg() {
  [ "${PANEL_AUTOFIX_DRY:-0}" = 1 ] && { echo "TG: $1"; return 0; }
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
stop() { echo "STOP: $1"; tg "🛠️ 평가단 지적 자동 수정: $1"; exit 0; }

items=$("$PY" - "$review" "$MAX_ITEMS" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
limit = int(sys.argv[2])
order = {g: i for i, g in enumerate(d.get("top") or [])}
rows = [t for t in d.get("threads") or [] if t.get("verdict") == "accept"]
rows.sort(key=lambda t: (order.get(t["id"], 99), -int(t.get("severity") or 0)))
out = []
for t in rows[:limit]:
    out.append(f"[{t['id']}] {t.get('title','')}\n  화면: {t.get('page','')}\n  제안: {t.get('fix','')}\n  판정: {t.get('decision','')}")
print("\n\n".join(out))
PY
) || stop "평가 결과를 읽지 못했어요."
[ -n "$items" ] || { echo "nothing accepted"; exit 0; }

git -C "$REPO" fetch -q origin || stop "실험 사이트 코드를 확인하지 못했어요."
name="panel-fix-$(TZ=Asia/Seoul date +%Y%m%d-%H%M)"
dir="$WT/$name"
git -C "$REPO" worktree add -q -b "agent/claude/$name" "$dir" origin/lab || stop "작업 폴더를 못 만들었어요."
cd "$dir"

prompt="밥도둑 가상 평가단이 채택한 지적입니다. 이 작업 폴더($dir)에서 작은 화면·문구 수정만 하세요.

$items

규칙:
- AGENTS.md와 지적이 가리키는 파일만 읽으세요. 넓게 찾아보지 말고 필요한 곳만 보세요.
- 고쳐도 되는 것: CSS, 화면 스크립트(js/), 페이지 HTML, i18n/ko.json·en.json(두 파일 같은 키), 관련 테스트와 docs 문장.
- 건너뛸 것(주인 결정): 화면 배치 순서 바꾸기, 새 기능, 무언가 없애기, 주인이 정한 문구, 근거가 '확인 못 함'인 것, 큰 리팩터링.
- 손대지 말 것: supabase/, scripts/ggongbab/, scripts/panel/, .github/, schemas/, data/, inputs/, vercel.json, .claude/, AGENTS.md, CLAUDE.md, 시각 기준선 이미지.
- 공용 메뉴·푸터는 shared/ 를 고친 뒤 python scripts/sync_site_chrome.py 를 실행하세요. JS·CSS·i18n을 고친 뒤에도 그 명령을 실행하세요.
- 확인은 바꾼 부분의 테스트만 짧게 돌리세요(전체 검사는 이 다음에 따로 돌아요). 커밋·푸시는 하지 마세요.
- 끝나면 아래 형식의 JSON 한 덩어리만 답하세요(설명 문장 없이):
{\"fixed\": [{\"id\": \"g4\", \"what\": \"쉬운 한국어 한 문장\"}], \"skipped\": [{\"id\": \"g2\", \"why\": \"쉬운 한국어 한 문장\"}]}"

[ -s "$TOKEN_FILE" ] && export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$TOKEN_FILE")"
timeout -k 10 "$FIX_SECONDS" "$CLAUDE" -p "$prompt" --model sonnet --effort medium --permission-mode acceptEdits \
  --allowedTools Read Edit Write Glob Grep "Bash(python scripts/sync_site_chrome.py*)" \
  "Bash($PY scripts/sync_site_chrome.py*)" "Bash($PY -m pytest*)" "Bash(python -m pytest*)" "Bash(git diff*)" "Bash(git status*)" \
  --disallowedTools "Bash(git push*)" "Bash(git commit*)" "Bash(git reset*)" "Bash(git checkout*)" \
  --output-format json > "$STATE/autofix-claude.json" 2> "$STATE/autofix-claude.err"
rc=$?
report=$("$PY" - "$STATE/autofix-claude.json" <<'PY'
import json, re, sys
try:
    text = json.load(open(sys.argv[1], encoding="utf-8")).get("result") or ""
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
except Exception:
    print("(수정 보고를 읽지 못했어요)"); sys.exit(0)
lines = [f"✅ {r.get('id','')} {r.get('what','')}" for r in data.get("fixed") or []]
lines += [f"⏸️ {r.get('id','')} {r.get('why','')}" for r in data.get("skipped") or []]
print("\n".join(lines) or "(보고 없음)")
PY
)
[ "$rc" = 0 ] || stop "수정 프로그램이 끝까지 돌지 못했어요(코드 $rc). 고치던 내용은 $name 에 남겨 뒀어요.
$report"

"$PY" scripts/sync_site_chrome.py > /dev/null || stop "공용 화면 동기화가 안 됐어요. $name 에 남겨 뒀어요."
changed=$(git status --porcelain | awk '{print $2}')
if [ -z "$changed" ]; then
  git -C "$REPO" worktree remove "$dir" && git -C "$REPO" branch -D "agent/claude/$name" > /dev/null
  tg "🛠️ 평가단 지적 중 바로 고칠 작은 일은 없었어요.
$report"
  exit 0
fi
bad=$(printf '%s\n' "$changed" | grep -E '^(supabase/|scripts/ggongbab/|scripts/panel/|\.github/|schemas/|data/|inputs/|vercel\.json|\.claude/|AGENTS\.md|CLAUDE\.md)|baseline' || true)
[ -z "$bad" ] || stop "고치면 안 되는 파일을 건드려서 올리지 않았어요: $(echo $bad). $name 에 남겨 뒀어요."
git add -- $changed
lines=$(git diff --cached --numstat | awk '{s+=$1+$2} END {print s+0}')
[ "$lines" -le "$MAX_LINES" ] || stop "바뀐 줄이 너무 많아서($lines줄) 올리지 않았어요. $name 에 남겨 뒀어요."

if ! "$PY" scripts/check_all.py --quick > "$STATE/autofix-check.log" 2>&1; then
  stop "빠른 검사에 실패해서 올리지 않았어요. $name 에 남겨 뒀어요.
$report"
fi
if ! BABDODUK_CHROME_VISUAL=skip timeout 1200 "$PY" scripts/check_site_ui.py > "$STATE/autofix-ui.log" 2>&1; then
  stop "화면 검사에 실패해서 올리지 않았어요. $name 에 남겨 뒀어요.
$report"
fi

git -c user.name=joshualikaist commit -q -m "panel fixes: small accepted findings of the $(TZ=Asia/Seoul date +%F) review

$(printf '%s\n' "$report" | sed 's/^/  /')

Agent: Claude" || stop "저장(commit)을 못 했어요. $name 에 남겨 뒀어요."
[ "${PANEL_AUTOFIX_DRY:-0}" = 1 ] && { echo "DRY: committed $(git rev-parse --short HEAD) in $dir, not pushed"; exit 0; }
git fetch -q origin || stop "실험 브랜치 확인에 실패했어요. $name 에 남겨 뒀어요."
others=$(git log --format='%an %h %s' HEAD..origin/lab | grep -v '^babdoduk-content-bot ' | grep -v ' panel: automatic review ' || true)
[ -z "$others" ] || stop "그사이 실험 사이트에 다른 변경이 올라와서 멈췄어요. Claude가 합쳐서 올릴게요. $name 에 남겨 뒀어요."
git merge -q --no-edit origin/lab || stop "최신 실험 사이트와 합치지 못했어요. $name 에 남겨 뒀어요."
git push -q "$REMOTE" HEAD:lab || stop "실험 사이트에 올리지 못했어요. $name 에 남겨 뒀어요."
sha=$(git rev-parse --short HEAD)
git -C "$OPS" fetch -q origin && git -C "$OPS" merge --ff-only -q origin/lab || true
cd "$REPO" && git worktree remove "$dir" && git branch -D "agent/claude/$name" > /dev/null
tg "🛠️ 평가단 지적을 고쳐서 실험 사이트에 올렸어요($sha, 검사 통과).
$report

https://babdoduk-lab.vercel.app"
echo "done: $sha"
