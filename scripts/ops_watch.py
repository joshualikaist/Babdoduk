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


def collect(state, now):
    rows = state.setdefault("rows", {})
    runs = github("actions/workflows/ggongbab-refresh.yml/runs?branch=main&per_page=50")["workflow_runs"]
    recent = [r for r in runs if now.timestamp() - dt.datetime.fromisoformat(
        r["created_at"].replace("Z", "+00:00")).timestamp() < 86400]
    keys = {str(r["id"]) + "-" + str(r["run_attempt"]) for r in recent}
    for key in list(rows):
        if key not in keys:
            del rows[key]
    issues = set()
    complete = [r for r in recent if r["status"] == "completed" and r["conclusion"] != "cancelled"]
    if not complete or complete[0]["conclusion"] != "success":
        issues.add("꽁밥 갱신 실패 또는 기록 없음")
    successes = [dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00")).timestamp()
                 for r in complete if r["conclusion"] == "success"]
    if successes:
        state["last_refresh"] = max(successes)
    if 11 <= now.hour < 22 and not any(r["conclusion"] == "success" and
               (now - dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))).total_seconds()
               < 10800 for r in complete):
        issues.add("최근 3시간 갱신 성공 기록 없음")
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
                break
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
        if now.hour >= 3 and menu["date"] != now.date().isoformat():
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
        "비밀키 경고", "갱신 안전 한도 도달", "의존성 보안 경고"))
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
