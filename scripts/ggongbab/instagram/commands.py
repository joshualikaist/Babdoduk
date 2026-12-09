# -*- coding: utf-8 -*-
"""Slash commands of the ops bot (owner 2026-12-09: "봇에 슬래시 치면 되는 기능"). Telegram shows them as a
menu when the owner types "/" (setMyCommands, scoped to the owner's chat only). The radar answers them in
handle_updates; docs/INSTAGRAM_RADAR.md lists them. /today and /week read the published list only
(the live latest.json, or this checkout's copy when the site cannot be reached)."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

KST = timezone(timedelta(hours=9))
LIVE_FEED = "https://www.babdodukms.com/data/ggongbab/latest.json"
LOCAL_FEED = Path(__file__).resolve().parents[3] / "data" / "ggongbab" / "latest.json"
COMMANDS = (
    ("today", "오늘 꽁밥 목록"),
    ("week", "앞으로 7일 꽁밥 목록"),
    ("edit", "사진 편집 쓰는 법"),
    ("font", "편집 글씨체 고르기"),
    ("style", "편집 꾸미기 (상자·필터·효과)"),
    ("tone", "편집 말투 고르기"),
    ("trend", "요즘 유행 말 보기·공부"),
    ("sign", "편집 사진에 서명 넣기"),
    ("status", "운영 상태 점검"),
    ("refresh", "꽁밥 지금 갱신"),
    ("login", "포털 로그인 요청"),
    ("help", "명령 목록"),
)
NAMES = {name for name, _ in COMMANDS}
WEEKDAYS = "월화수목금토일"

HELP = "🤖 쓸 수 있는 명령\n\n" + "\n".join(f"/{name} {label}" for name, label in COMMANDS) + \
    "\n\n채팅창에 / 만 쳐도 목록이 떠요."
EDIT_HELP = ("✂️ 사진 편집 쓰는 법\n\n"
             "기본: 사진들 보내기 (글 없이) → \"편집 멘트\" 보내기 → 1~2분 뒤 완성본\n\n"
             "• 사진마다 다른 멘트: 사진 3장 → 편집 A → 편집 B → 편집 C (순서대로 짝지어요)\n"
             "• 한 사진에 상자 여러 개: 한 메시지 안에서 줄을 바꿔 쓰기 (줄 하나 = 상자 하나)\n"
             "• 게시물 여러 개: 사진 → 편집 → 사진 → 편집\n"
             "• \"편집\"만 보내면 멘트는 알아서 짧게 넣어요\n"
             "• \"편집\"을 깜빡하면 버튼으로 물어봐요 (✂️ 게시물 / 💬 그냥 메시지)\n"
             "• 꾸미기 주문은 [ ] 안에: 편집 라멘 맛집 [노랑 상자, 손글씨, 네온]\n"
             "• 강조할 말은 *별표*로: 오늘 학식 *고트*\n"
             "• 원본 화질로 보내려면 사진을 파일로 보내도 돼요\n\n"
             "고치기: 완성본에 답장하거나 \"수정 2번 글씨 위로\"처럼 보내기\n"
             "완성본 아래 버튼: 다른 스타일 6개, 글씨체, 스토리용, 원본 파일, 표지, 문구 더, 되돌리기\n\n"
             "기본 모양 정하기: /font 글씨체, /style 상자·필터·효과, /tone 말투, /sign 서명, /trend 유행 말\n"
             "사진은 최대 20장, 보낸 뒤 1시간 안에 \"편집\"을 보내 주세요.")


def command(text: str) -> str:
    """The command a message is ("/today", "/today@bot", "/today 아무거나"), or ""; unknown ones and /start are "help"."""
    match = re.fullmatch(r"/([^\s@/]+)(?:@\w+)?(?:\s.*)?", (text or "").strip(), re.S)
    if not match:
        return ""
    name = match.group(1).lower()
    return name if name in NAMES else "help"


def argument(text: str) -> str:
    """What follows the command ("/font 3" -> "3")."""
    match = re.fullmatch(r"/[^\s@/]+(?:@\w+)?\s+(.*)", (text or "").strip(), re.S)
    return match.group(1).strip() if match else ""


def feed(opener: Callable = urllib.request.urlopen) -> Optional[dict]:
    try:
        with opener(urllib.request.Request(LIVE_FEED, headers={"User-Agent": "babdoduk-bot"}), timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        pass
    try:
        return json.loads(LOCAL_FEED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _at(value) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(value)).astimezone(KST)
    except (TypeError, ValueError):
        return None


def _day(d: date) -> str:
    return f"{d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})"


def _line(event: dict) -> str:
    place = event.get("location") or {}
    where = str(place.get("name") or "")
    for extra in (place.get("building"), place.get("room")):   # only when the name does not say it already
        if extra and str(extra) not in where:
            where = f"{where} {extra}".strip()
    food = (event.get("food") or {}).get("description") or ""
    rows = [f"• {event.get('timeText') or '시간 미정'} {event.get('title') or '(제목 없음)'}"]
    detail = " · ".join(v for v in (f"📍 {where}" if where else "", food) if v)
    if detail:
        rows.append(f"  {detail}")
    if event.get("eligibility"):
        rows.append(f"  대상: {str(event['eligibility'])[:80]}")
    return "\n".join(rows)


def listing(data: Optional[dict], now: float, days: int) -> str:
    """Events from today for `days` days (one already running counts for today), grouped by day."""
    if not data:
        return "꽁밥 목록을 읽지 못했어요. 잠시 뒤 다시 해 주세요."
    today = datetime.fromtimestamp(now, KST).date()
    last = today + timedelta(days=days - 1)
    by_day: dict = {}
    for event in data.get("events") or []:
        start, end = _at(event.get("startAt")), _at(event.get("endAt"))
        if start is None:
            continue
        day = start.date()
        if day < today and end is not None and end.date() >= today:
            day = today
        if today <= day <= last:
            by_day.setdefault(day, []).append((start, event))
    title = "오늘 꽁밥" if days == 1 else f"앞으로 {days}일 꽁밥"
    if not by_day:
        return f"🍱 {title}: 아직 없어요."
    count = sum(len(v) for v in by_day.values())
    out = [f"🍱 {title} {count}건" + (f" · {_day(today)}" if days == 1 else "")]
    for day in sorted(by_day):
        out.append("")
        if days > 1:
            out.append(f"[{_day(day)}]")
        out += [_line(e) for _, e in sorted(by_day[day], key=lambda pair: pair[0])]
    made = _at(data.get("generatedAt"))
    if made:
        out += ["", f"기준: {made.strftime('%m-%d %H:%M')} 갱신본"]
    return "\n".join(out)[:4000]


def menu(chat_id: str) -> dict:
    """The setMyCommands payload, for the owner's chat only."""
    return {"commands": [{"command": name, "description": label} for name, label in COMMANDS],
            "scope": {"type": "chat", "chat_id": int(chat_id)}}
