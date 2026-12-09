#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the owner's photo post from one job folder and send it back on Telegram (docs/POST_EDIT.md).

    python scripts/postedit/run.py .local/post-edit/<job>                    # a new album
    python scripts/postedit/run.py .local/post-edit/<job> --revise "2번 글씨 위로"
    python scripts/postedit/run.py <job> --dry                                 # draw only, send nothing

A light model (Sonnet, low effort) looks at the photos and the owner's words and returns the plan: which
photo goes where, the words of each box in the owner's playful tone ("킹받는 느낌", owner 2026-12-09), the
box colour and height, and a post text. It keeps to what the owner wrote: no new times, places, numbers
or names. Without the model the owner's words are used as they are, one paragraph per photo.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))

from postedit.jobs import read_job, write_job, Jobs  # noqa: E402
from postedit.render import render  # noqa: E402

ROOT = HERE.parents[2]
CLAUDE = os.environ.get("POST_EDIT_CLAUDE", str(Path.home() / ".local/bin/claude"))
TOKEN_FILE = Path.home() / ".config/babdoduk/credentials/claude-oauth-token"
QUIET_SECONDS, MAX_WAIT = 8, 240    # the album (and its 편집 texts) arrived when nothing came for QUIET_SECONDS
TEXT_QUIET_SECONDS = 25     # a job started by a 편집 text: time to type the next paragraph
MODEL_TIMEOUT = 300

PROMPT = """너는 인스타그램 게시물 편집을 돕는다. 결과는 사진 위에 흰(또는 검은) 상자를 놓고 그 위에 글씨를 얹은 게시물이다.
사진 {n}장 (Read 도구로 직접 보고 판단해라):
{photos}

주인이 쓴 멘트 (빈 줄로 나뉜 문단 수가 사진 수와 같으면 문단 하나가 사진 하나다: 그 순서와 짝을 지켜라):
<<<
{text}
>>>

규칙
- 말투: 킹받는 느낌의 반말 일기체. 짧게 끊고 느낌표·물음표를 넉넉히 (!!, ?!, .., ㅋㅋ 정도). 주인 말을 살리면서 맛만 더한다.
- 사실은 주인 멘트에 있는 것만. 시간·장소·숫자·이름·가격을 새로 지어내지 마라. 멘트가 모자라면 사실 주장이 없는 짧은 감탄 정도만.
- 이모지 금지 (글꼴에 없다).
- 사진 한 장에 상자 1~2개, 상자 하나는 1~3줄, 한 줄은 16자 안팎. 상자 안 줄바꿈은 \\n.
- 문단과 사진이 짝지어져 있지 않으면: 첫 장은 가장 눈길을 끄는 사진으로, 순서를 바꾸거나 흔들린 사진을 빼도 된다.
- at: 상자 묶음의 세로 중심 (0.15 위 ~ 0.85 아래). 얼굴이나 음식의 핵심을 가리지 않는 곳. 보통 0.62 근처.
- style: 보통 "white"(흰 상자 검은 글씨). 사진이 아주 밝으면 "black".
- caption: 인스타 게시글 본문 제안. 같은 말투로 2~4줄, 끝에 해시태그 3~5개.
{revision}
마지막에 JSON 하나만 출력: {{"pages":[{{"photo":1,"blocks":["첫 상자\\n둘째 줄","둘째 상자"],"style":"white","at":0.62}}],"caption":"..."}}
"""

REVISION = """
이번에는 고치기다. 지난 결과(pages 순서대로 주인이 본 1번, 2번, ...):
{previous}
주인 요청: "{ask}"
요청한 것만 바꾸고 나머지는 그대로 둬라. "2번"은 지난 결과의 두 번째 장이다.
"""


def wait_quiet(job: Path, sleep: Callable = time.sleep, now: Callable = time.time) -> None:
    start, seen, since = now(), -1, now()
    while now() - start < MAX_WAIT:
        count = len(Jobs.photos(job)) + len(read_job(job).get("texts") or [])
        if count != seen:
            seen, since = count, now()
        elif now() - since >= (TEXT_QUIET_SECONDS if read_job(job).get("from_text") else QUIET_SECONDS):
            return
        sleep(1)


def first_json(text: str) -> Optional[dict]:
    start = text.find("{")
    while start != -1:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value
        except ValueError:
            pass
        start = text.find("{", start + 1)
    return None


def checked(plan: Optional[dict], n: int) -> Optional[dict]:
    """Only what the renderer can draw: known photos, at most 3 boxes of 80 characters, a known style."""
    if not isinstance(plan, dict):
        return None
    pages = []
    for page in plan.get("pages") or []:
        if not isinstance(page, dict):
            continue
        try:
            photo = int(page.get("photo"))
            at = float(page.get("at", 0.62))
        except (TypeError, ValueError):
            continue
        if not 1 <= photo <= n:
            continue
        blocks = [str(b).strip()[:80] for b in (page.get("blocks") or []) if str(b).strip()][:3]
        style = page.get("style") if page.get("style") in ("white", "black") else "white"
        pages.append({"photo": photo, "blocks": blocks, "style": style, "at": min(0.85, max(0.15, at))})
    return {"pages": pages[:10], "caption": str(plan.get("caption") or "")[:2000]} if pages else None


def plain(text: str, n: int) -> dict:
    """Without the model: the owner's paragraphs, one per photo in order (the rest in the last one)."""
    parts = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    if len(parts) > n:
        parts = parts[:n - 1] + ["\n".join(parts[n - 1:])]
    return {"pages": [{"photo": i + 1, "blocks": [parts[i]] if i < len(parts) else [], "style": "white", "at": 0.62}
                      for i in range(n)], "caption": text or ""}


def ask_model(job: Path, photos: list[Path], text: str, previous: Optional[dict], ask: str,
              run: Callable = subprocess.run) -> Optional[dict]:
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(photos, 1))
    revision = REVISION.format(previous=json.dumps(previous, ensure_ascii=False), ask=ask) if ask else ""
    prompt = PROMPT.format(n=len(photos), photos=listing, text=text or "(없음)", revision=revision)
    env = dict(os.environ)
    if TOKEN_FILE.is_file() and TOKEN_FILE.stat().st_size:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = TOKEN_FILE.read_text(encoding="utf-8").strip()
    try:
        done = run([CLAUDE, "-p", prompt, "--model", "sonnet", "--effort", "low", "--allowedTools", "Read",
                    "--max-turns", "15", "--output-format", "json"],
                   cwd=str(job), env=env, capture_output=True, text=True, timeout=MODEL_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        print("POST_EDIT_MODEL_FAILED", flush=True)
        return None
    try:
        result = json.loads(done.stdout or "{}").get("result") or ""
    except ValueError:
        result = ""
    plan = checked(first_json(result), len(photos))
    if plan is None:
        print(f"POST_EDIT_MODEL_FAILED exit={done.returncode}", flush=True)
    return plan


def draw(job: Path, photos: list[Path], plan: dict) -> list[Path]:
    out = job / "out"
    out.mkdir(mode=0o700, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    return [render(photos[p["photo"] - 1], p["blocks"], p["style"], p["at"], out / f"{i:02d}.jpg")
            for i, p in enumerate(plan["pages"], 1)]


def send(bot, pages: list[Path], caption: str) -> list[int]:
    """The album (or one photo), then a note to reply to; the ids of every message, for a reply later."""
    ids = []
    for start in range(0, len(pages), 10):
        chunk = pages[start:start + 10]
        if len(chunk) == 1:
            result = bot._call("sendPhoto", {"chat_id": bot.chat_id},
                               files={"photo": (chunk[0].name, "image/jpeg", chunk[0].read_bytes())})
            ids.append(int(result.get("message_id", 0)))
        else:
            media = [{"type": "photo", "media": f"attach://p{i}"} for i in range(len(chunk))]
            files = {f"p{i}": (p.name, "image/jpeg", p.read_bytes()) for i, p in enumerate(chunk)}
            result = bot._call("sendMediaGroup", {"chat_id": bot.chat_id, "media": media}, files=files)
            ids += [int(m.get("message_id", 0)) for m in (result if isinstance(result, list) else [])]
    note = (f"✂️ 편집본 {len(pages)}장 나왔어요!\n"
            "고칠 게 있으면 이 메시지에 답장해 주세요.\n예) 2번 글씨 위로 / 3번 빼 줘 / 전부 검은 상자로 / 1번 멘트 더 웃기게")
    if caption:
        note += "\n\n📝 게시글 문구 제안\n" + caption
    result = bot._call("sendMessage", {"chat_id": bot.chat_id, "text": note[:4000]})
    ids.append(int(result.get("message_id", 0)))
    return [i for i in ids if i]


def make_bot(local: Path):
    from ggongbab.instagram.telegram_review import Bot, credentials
    token, chat = credentials(local)
    return Bot(token, chat, timeout=60) if token and chat else None


def main(argv=None, bot=None, model: Callable = ask_model, wait: Callable = wait_quiet) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("job", type=Path)
    parser.add_argument("--revise", default="")
    parser.add_argument("--local", type=Path, default=ROOT / ".local")
    parser.add_argument("--dry", action="store_true", help="draw only; send nothing")
    args = parser.parse_args(argv)
    job = args.job.resolve()
    if bot is None and not args.dry:
        bot = make_bot(args.local)

    def say(text: str) -> None:
        if bot is not None:
            try:
                bot.say(text)
            except RuntimeError:
                print("POST_EDIT_TELEGRAM_FAILED", flush=True)

    with open(job / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)        # one run of a job at a time (a change waits for the first)
        data = read_job(job)
        if not args.revise:
            wait(job)
            data["state"] = "drawing"
            write_job(job, data)
        photos = Jobs.photos(job)
        if not photos:
            say("✂️ 편집할 사진을 못 받았어요. 사진과 함께 첫 줄에 \"편집\"이라고 써서 다시 보내 주세요.")
            data["state"] = "failed"
            write_job(job, data)
            return 1
        previous = data.get("plan") if args.revise else None
        if args.revise and not previous:
            say("✂️ 고칠 편집본을 찾지 못했어요.")
            return 1
        plan = model(job, photos, data.get("text", ""), previous, args.revise)
        if plan is None:
            if args.revise:
                say("✂️ 이번 수정은 못 했어요. 조금 뒤에 다시 답장해 주세요.")
                return 1
            plan = plain(data.get("text", ""), len(photos))
        pages = draw(job, photos, plan)
        data.update(plan=plan, state="done")
        write_job(job, data)
        if args.dry or bot is None:
            print("POST_EDIT_DRAWN", *map(str, pages), flush=True)
            return 0
        try:
            ids = send(bot, pages, plan.get("caption", ""))
        except RuntimeError as error:
            print(f"POST_EDIT_TELEGRAM_FAILED {error}", flush=True)
            return 1
        data = read_job(job)
        data["replies"] = (data.get("replies") or []) + ids
        write_job(job, data)
        print("POST_EDIT_SENT", len(pages), flush=True)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
