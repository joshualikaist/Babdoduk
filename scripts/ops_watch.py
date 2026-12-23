"""Read-only production checks. No database access. Run on the operator PC."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path.home() / "Babdoduk-ops"
STATE = ROOT / ".local" / "ops-watch.json"
KST = ZoneInfo("Asia/Seoul")
BREAK_ALARM_SECONDS = 5400
# What the refresh leaves when its AI model is gone (refresh_ggongbab.announce_model). Told at once.
MODEL_ISSUES = {"backup": "인공지능 모델이 사라져 예비 모델로 처리 중",
                "none": "쓸 수 있는 인공지능 모델 없음, 새 꽁밥 글 처리 멈춤"}


def github(path):
    result = subprocess.run(["gh", "api", "repos/joshualikaist/Babdoduk/" + path],
                            timeout=20, capture_output=True, check=True)
    return json.loads(result.stdout)


def site(path):
    with urllib.request.urlopen("https://www.babdodukms.com/" + path, timeout=12) as r:
        if r.status != 200:
            raise ValueError()
        return r.read(2_000_000)


def totals(notes):
    seen = {}
    for note in notes:
        match = re.fullmatch(r"BBOPS1 (refresh|sync) (\d+) (\d+) (\d+) ([01])", note["message"].strip())
        if match:
            seen[match[1]] = list(map(int, match.groups()[1:]))
    if not seen:
        return None
    return [sum(col) for col in zip(*seen.values())]


def model_state(notes):
    """"backup", "none" or "" from one run's annotations."""
    found = {m[1] for m in (re.fullmatch(r"BBMODEL1 (backup|none)", n["message"].strip()) for n in notes) if m}
    return "none" if "none" in found else "backup" if found else ""


def break_slots(now):
    """The day's refresh hours (KST) in the winter break, or () in term time. One definition, shared
    with the radar's keep-alive, so the schedule and its alarm cannot drift apart."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from ggongbab.dispatch import BREAK_MONTHS, BREAK_SLOT_HOURS
    return BREAK_SLOT_HOURS if now.month in BREAK_MONTHS else ()


def refresh_overdue(now, successes):
    """The warning to raise when the daytime refresh is late, or "". Term time: no success for three
    hours. Winter break: no success since a slot that is 90 minutes old (the radar backs up a missed
    scheduled run after 45), because the slots themselves are three and six hours apart."""
    slots = break_slots(now)
    if not slots:
        late = 11 <= now.hour < 22 and not any(now.timestamp() - t < 10800 for t in successes)
        return "최근 3시간 갱신 성공 기록 없음" if late else ""
    if now.hour >= 22:
        return ""
    starts = [now.replace(hour=h, minute=0, second=0, microsecond=0).timestamp() for h in slots]
    due = [t for t in starts if now.timestamp() - t >= BREAK_ALARM_SECONDS]
    late = bool(due) and not any(t >= due[-1] for t in successes)
    return "방학 정해진 시각 갱신 성공 기록 없음" if late else ""


def collect(state, now):
    rows, models = state.setdefault("rows", {}), state.setdefault("models", {})
    runs = github("actions/workflows/ggongbab-refresh.yml/runs?branch=main&per_page=50")["workflow_runs"]
    recent = [r for r in runs if now.timestamp() - dt.datetime.fromisoformat(
        r["created_at"].replace("Z", "+00:00")).timestamp() < 86400]
    keys = {str(r["id"]) + "-" + str(r["run_attempt"]) for r in recent}
    for key in list(rows):
        if key not in keys:
            del rows[key]
            models.pop(key, None)
    issues = set()
    complete = [r for r in recent if r["status"] == "completed" and r["conclusion"] != "cancelled"]
    if not complete or complete[0]["conclusion"] != "success":
        issues.add("꽁밥 갱신 실패 또는 기록 없음")
    successes = [dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00")).timestamp()
                 for r in complete if r["conclusion"] == "success"]
    if successes:
        state["last_refresh"] = max(successes)
    overdue = refresh_overdue(now, successes)
    if overdue:
        issues.add(overdue)
    for r in complete:
        key = str(r["id"]) + "-" + str(r["run_attempt"])
        if key in rows:
            continue
        if r["created_at"] < state["start"]:
            continue
        jobs = github(f'actions/runs/{r["id"]}/jobs')["jobs"]
        for job in jobs:
            if job["name"] == "refresh":
                notes = github(f'check-runs/{job["id"]}/annotations?per_page=100')
                rows[key] = totals(notes)
                if model_state(notes):
                    models[key] = model_state(notes)
                break
    issues.update(MODEL_ISSUES[found] for found in models.values())
    if sum(row is None for row in rows.values()) >= 2:
        issues.add("갱신 사용량 계측 누락")
    return issues


def forecast(rows):
    measured = [r for r in rows.values() if r is not None]
    if not measured:
        return "꽁밥 DB 계측 대기", set()
    calls, wire, ai, stops = map(sum, zip(*measured))
    n = len(measured)
    gb = wire / n * max(48, n) * 30 / 1e9
    issues = set()
    if stops:
        issues.add("갱신 안전 한도 도달")
    if n >= 3 and gb >= 3.5:
        issues.add("꽁밥 DB 월 예상 전송량 3.5GB 이상")
    if any(r[0] >= 400 or r[1] >= 1_200_000 or r[2] >= 8 for r in measured):
        issues.add("갱신 1회 사용량 급증")
    return (f"최근 24시간 내 측정 {n}회 · DB {calls}건 · AI {ai}회\n"
            f"DB 응답 {wire / 1e6:.2f}MB · 30일 환산 {gb:.2f}GB (꽁밥 작업만)"), issues


def security():
    issues = set()
    for path, title in [("secret-scanning", "비밀키 경고"), ("dependabot", "의존성 보안 경고")]:
        if github(path + "/alerts?state=open&per_page=1"):
            issues.add(title)
    return issues


def inspect(state, now):
    issues = set()
    try:
        if b"<html" not in site("index.html?nocount=1").lower():
            issues.add("홈 응답 오류")
        menu = json.loads(site("data/kaist-menu/latest.json"))
        # In the break the first menu run starts at 09:07, and GitHub can start it hours late.
        if now.hour >= (12 if break_slots(now) else 3) and menu["date"] != now.date().isoformat():
            issues.add("오늘 학식 미갱신")
        if not isinstance(json.loads(site("data/ggongbab/latest.json"))["events"], list):
            issues.add("꽁밥 목록 형식 오류")
    except Exception:
        issues.add("사이트 또는 공개 데이터 조회 실패")
    try:
        issues.update(collect(state, now))
    except Exception:
        issues.add("자동 갱신 기록 확인 실패")
    try:
        issues.update(security())
    except Exception:
        issues.add("보안 경고 확인 실패")
    summary, alarms = forecast(state.get("rows", {}))
    return summary, issues | alarms


def message(state, now, issues, summary):
    old = state.get("counts", {})
    counts = {k: old.get(k, 0) + 1 for k in issues}
    state["counts"] = counts
    active = sorted(k for k, v in counts.items() if v >= 2 or k in (
        "비밀키 경고", "갱신 안전 한도 도달", "의존성 보안 경고", *MODEL_ISSUES.values()))
    week = now.date().isoformat()
    weekly = now.weekday() == 6 and now.hour >= 19 and state.get("weekly") != week
    if not weekly and not set(active).difference(state.get("sent", [])):
        state["sent"] = sorted(set(state.get("sent", [])).intersection(issues))
        return None
    title = "밥도둑 일요일 운영 점검" if weekly else "밥도둑 운영 경고"
    return (title + "\n" + ("\n".join(active) or "현재 확인된 경고 없음") + "\n" + summary,
            active, week if weekly else state.get("weekly"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    now = dt.datetime.now(KST)
    state = json.loads(STATE.read_text()) if STATE.exists() else {
        "start": now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    summary, issues = inspect(state, now)
    notice = message(state, now, issues, summary)
    print(summary, sorted(issues))
    sys.path.insert(0, str(ROOT / "scripts"))
    from ggongbab.notify import local_notifier, SENT
    notifier = local_notifier(ROOT / ".local")
    if args.dry_run:
        print("notifier configured", notifier is not None)
        return
    failed = False
    if notice:
        text, active, week = notice
        if notifier and notifier.send(text) == SENT:
            state.update(sent=active, weekly=week)
        else:
            failed = True
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE)
    if failed:
        raise SystemExit("Operator notification failed")


if __name__ == "__main__":
    main()
