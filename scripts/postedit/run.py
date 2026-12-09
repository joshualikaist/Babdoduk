#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the owner's photo post from one job folder and send it back on Telegram (docs/POST_EDIT.md).

    python scripts/postedit/run.py .local/post-edit/<job>                    # a new post
    python scripts/postedit/run.py .local/post-edit/<job> --revise "2번 글씨 위로"
    python scripts/postedit/run.py <job> --dry                                 # draw only, send nothing

The owner's messages fix the shape when they can (`skeleton`): each "편집" text (or each paragraph of a
single one) is one photo in order, each line is one box, and with one photo every line is a box on it.
A light model (Sonnet, low effort) then only reworks the words of each box in the owner's playful tone
("킹받는 느낌", owner 2026-12-09), and picks the box colour, the height and the crop centre from the photos.
When the shape is not fixed (say three photos and one line), the model also spreads the words over the
photos. It keeps to what the owner wrote: no new times, places, numbers or names. Without the model the
owner's words go on as written, and the result says so.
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
import traceback
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))

from postedit.jobs import MAX_PHOTOS, read_job, write_job, Jobs  # noqa: E402
from postedit.render import render  # noqa: E402

ROOT = HERE.parents[2]
CLAUDE = os.environ.get("POST_EDIT_CLAUDE", str(Path.home() / ".local/bin/claude"))
TOKEN_FILE = Path.home() / ".config/babdoduk/credentials/claude-oauth-token"
QUIET_SECONDS = 8           # an album has arrived when nothing came for this long
TEXT_QUIET_SECONDS = 30     # a post started by a "편집" text: time to type the next one
MAX_WAIT = 300
MAX_BOXES = 4
MODEL_TIMEOUT = 300

PROMPT = """너는 인스타그램 게시물 편집을 돕는다. 결과는 사진 위에 흰(또는 검은) 상자를 놓고 그 위에 글씨를 얹은 게시물이다.
사진 {n}장 (Read 도구로 직접 보고 판단해라):
{photos}

주인이 쓴 멘트 전체:
<<<
{text}
>>>
{shape}
규칙
- 말투: 킹받는 느낌의 반말 일기체. 짧게 끊고 느낌표·물음표를 넉넉히 (!!, ?!, .., ㅋㅋ 정도). 주인 말을 살리면서 맛만 더한다.
- 사실은 주인 멘트에 있는 것만. 시간·장소·숫자·이름·가격을 새로 지어내지 마라. 멘트가 없으면 사실 주장이 없는 짧은 감탄만.
- 이모지 금지 (글꼴에 없다).
- 상자 하나는 1~3줄, 한 줄은 16자 안팎. 상자 안 줄바꿈은 \\n.
- at: 상자 묶음의 세로 중심 (0.15 위 ~ 0.85 아래). 얼굴이나 음식의 핵심을 가리지 않는 곳. 보통 0.62 근처.
- style: 보통 "white"(흰 상자 검은 글씨). 사진이 아주 밝으면 "black".
- fx, fy: 사진 속 주인공(얼굴이나 음식)의 중심 (0~1, 왼쪽 위가 0). 4:5 세로로 자를 때 이 점이 남는다.
- caption: 인스타 게시글 본문 제안. 같은 말투로 2~4줄, 끝에 해시태그 3~5개.
{revision}
마지막에 JSON 하나만 출력: {{"pages":[{{"photo":1,"blocks":["첫 상자\\n둘째 줄","둘째 상자"],"style":"white","at":0.62,"fx":0.5,"fy":0.5}}],"caption":"..."}}
"""

FIXED = """
상자 구성은 주인이 정했다 (pages 순서 = 아래 순서):
{skeleton}
- 사진 순서와 사진마다의 상자 수·순서를 절대 바꾸지 마라. 각 상자의 문장만 다듬어라.
"""

FREE = """
멘트를 사진에 나눠 넣어라. 주인 멘트의 줄바꿈은 상자를 나누는 것이다. 사진 한 장에 상자 0~3개.
첫 장은 가장 눈길을 끄는 사진으로, 순서를 바꾸거나 흔들린 사진을 빼도 된다.
"""

REVISION = """
이번에는 고치기다. 지난 결과(pages 순서대로 주인이 본 1번, 2번, ...):
{previous}
주인 요청: "{ask}"
요청한 것만 바꾸고 나머지는 그대로 둬라. "2번"은 지난 결과의 두 번째 장이다.
"""


# --- the shape of the post --------------------------------------------------------------------------
def lines(text: str) -> list[str]:
    """One box per line; lines beyond MAX_BOXES join the last box."""
    out = [l.strip() for l in (text or "").splitlines() if l.strip()]
    return out[:MAX_BOXES - 1] + ["\n".join(out[MAX_BOXES - 1:])] if len(out) > MAX_BOXES else out


def units(data: dict) -> list[str]:
    """Several "편집" texts: one each. One text: its paragraphs (split by blank lines)."""
    texts = [t for t in (data.get("texts") or []) if (t or "").strip()]
    if len(texts) >= 2:
        return texts
    text = texts[0] if texts else data.get("text", "")
    return [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def skeleton(data: dict, n: int) -> Optional[list[dict]]:
    """The boxes of each photo when the owner's messages fix them, else None (the model spreads them)."""
    parts = units(data)
    if not parts:
        return None
    if n == 1:
        return [{"photo": 1, "boxes": lines("\n".join(parts))}]
    if len(parts) == n:
        return [{"photo": i + 1, "boxes": lines(part)} for i, part in enumerate(parts)]
    return None


def page(photo: int, blocks: list, style: str = "white", at: float = 0.62, fx=None, fy=None) -> dict:
    return {"photo": photo, "blocks": blocks, "style": style, "at": at, "fx": fx, "fy": fy}


def plain(data: dict, n: int) -> dict:
    """Without the model: the owner's words as written (the fixed shape, or one part per photo in order)."""
    skel = skeleton(data, n)
    if skel:
        pages = [page(s["photo"], s["boxes"]) for s in skel]
    else:
        parts = units(data)
        if len(parts) > n:
            parts = parts[:n - 1] + ["\n".join(parts[n - 1:])]
        pages = [page(i + 1, lines(parts[i]) if i < len(parts) else []) for i in range(n)]
    return {"pages": pages, "caption": "", "verbatim": list(range(1, len(pages) + 1))}


# --- the model ----------------------------------------------------------------------------------------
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


def _unit(value) -> Optional[float]:
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return None


def checked(plan: Optional[dict], n: int, skel: Optional[list] = None) -> Optional[dict]:
    """Only what the renderer can draw: known photos, at most MAX_BOXES boxes of 80 characters, a known
    style. With a fixed shape, the photos and box counts are the owner's whatever the model returned."""
    if not isinstance(plan, dict):
        return None
    pages = []
    for raw in plan.get("pages") or []:
        if not isinstance(raw, dict):
            continue
        try:
            photo = int(raw.get("photo"))
            at = float(raw.get("at", 0.62))
        except (TypeError, ValueError):
            continue
        if not 1 <= photo <= n:
            continue
        blocks = [str(b).strip()[:80] for b in (raw.get("blocks") or []) if str(b).strip()][:MAX_BOXES]
        style = raw.get("style") if raw.get("style") in ("white", "black") else "white"
        pages.append(page(photo, blocks, style, min(0.85, max(0.15, at)), _unit(raw.get("fx")), _unit(raw.get("fy"))))
    caption = str(plan.get("caption") or "")[:2000]
    if skel:
        if len(pages) != len(skel):
            return {"pages": [page(s["photo"], s["boxes"]) for s in skel], "caption": caption,
                    "verbatim": list(range(1, len(skel) + 1))}
        merged, verbatim = [], []
        for number, (got, want) in enumerate(zip(pages, skel), 1):
            blocks, k = got["blocks"], len(want["boxes"])
            if k and len(blocks) > k:          # one box split in two: back into one, line by line
                blocks = blocks[:k - 1] + ["\n".join(blocks[k - 1:])]
            if len(blocks) != k:
                blocks = want["boxes"]
                verbatim.append(number)
            merged.append(got | {"photo": want["photo"], "blocks": blocks})
        return {"pages": merged, "caption": caption, "verbatim": verbatim}
    return {"pages": pages[:MAX_PHOTOS], "caption": caption, "verbatim": []} if pages else None


def ask_model(job: Path, photos: list[Path], text: str, previous: Optional[dict], ask: str,
              skel: Optional[list] = None, run: Callable = subprocess.run) -> Optional[dict]:
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(photos, 1))
    if ask:
        shape = ""
        revision = REVISION.format(previous=json.dumps(previous, ensure_ascii=False), ask=ask)
    else:
        shape = FIXED.format(skeleton="\n".join(f"{s['photo']}번 사진: {json.dumps(s['boxes'], ensure_ascii=False)}"
                                                for s in skel)) if skel else FREE
        revision = ""
    prompt = PROMPT.format(n=len(photos), photos=listing, text=text or "(없음)", shape=shape, revision=revision)
    env = dict(os.environ)
    if TOKEN_FILE.is_file() and TOKEN_FILE.stat().st_size:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = TOKEN_FILE.read_text(encoding="utf-8").strip()
    try:
        done = run([CLAUDE, "-p", prompt, "--model", "sonnet", "--effort", "low", "--allowedTools", "Read",
                    "--max-turns", "25", "--output-format", "json"],
                   cwd=str(job), env=env, capture_output=True, text=True, timeout=MODEL_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        print("POST_EDIT_MODEL_FAILED timeout", flush=True)
        return None
    try:
        result = json.loads(done.stdout or "{}").get("result") or ""
    except ValueError:
        result = ""
    plan = checked(first_json(result), len(photos), None if ask else skel)
    if plan is None:
        print(f"POST_EDIT_MODEL_FAILED exit={done.returncode}", flush=True)
    return plan


# --- waiting, drawing, sending ------------------------------------------------------------------------
def wait_quiet(job: Path, sleep: Callable = time.sleep, now: Callable = time.time) -> None:
    """Until the post stops gathering: an album QUIET_SECONDS after its last photo; a post started by a
    "편집" text TEXT_QUIET_SECONDS after its last text, or QUIET_SECONDS once every photo has its words."""
    start, seen, since = now(), -1, now()
    while now() - start < MAX_WAIT:
        data = read_job(job)
        photos = len(Jobs.photos(job))
        texts = len([t for t in (data.get("texts") or []) if (t or "").strip()])
        if photos + texts != seen:
            seen, since = photos + texts, now()
        else:
            quiet = now() - since
            if not data.get("from_text") and quiet >= QUIET_SECONDS:
                return
            if data.get("from_text") and (quiet >= TEXT_QUIET_SECONDS or (photos >= 2 and texts >= photos and quiet >= QUIET_SECONDS)):
                return
        sleep(1)


def draw(job: Path, photos: list[Path], plan: dict) -> tuple[list[Path], list[int]]:
    """The pages, and the photo numbers that could not be opened (left out)."""
    out = job / "out"
    out.mkdir(mode=0o700, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    pages, broken = [], []
    for p in plan["pages"]:
        focus = (p["fx"], p["fy"]) if p.get("fx") is not None and p.get("fy") is not None else None
        try:
            pages.append(render(photos[p["photo"] - 1], p["blocks"], p["style"], p["at"],
                                out / f"{len(pages) + 1:02d}.jpg", focus=focus))
        except (OSError, ValueError, SyntaxError):
            broken.append(p["photo"])
    if not pages:
        raise RuntimeError("POST_EDIT_NO_PAGE")
    return pages, broken


def call(bot, method: str, payload: dict, files: Optional[dict] = None, sleep: Callable = time.sleep):
    for attempt in (1, 2):
        try:
            return bot._call(method, payload, files=files) if files else bot._call(method, payload)
        except RuntimeError:
            if attempt == 2:
                raise
            sleep(3)


def send(bot, pages: list[Path], caption: str, notes: list[str], sleep: Callable = time.sleep) -> list[int]:
    """The album(s), the post text on its own (one tap copies it), then the note to reply to; the ids of
    every message, for a reply later."""
    ids = []
    for start in range(0, len(pages), 10):
        chunk = pages[start:start + 10]
        if len(chunk) == 1:
            result = call(bot, "sendPhoto", {"chat_id": bot.chat_id},
                          {"photo": (chunk[0].name, "image/jpeg", chunk[0].read_bytes())}, sleep)
            ids.append(int(result.get("message_id", 0)))
        else:
            media = [{"type": "photo", "media": f"attach://p{i}"} for i in range(len(chunk))]
            files = {f"p{i}": (p.name, "image/jpeg", p.read_bytes()) for i, p in enumerate(chunk)}
            result = call(bot, "sendMediaGroup", {"chat_id": bot.chat_id, "media": media}, files, sleep)
            ids += [int(m.get("message_id", 0)) for m in (result if isinstance(result, list) else [])]
    if caption:
        ids.append(int(call(bot, "sendMessage", {"chat_id": bot.chat_id, "text": caption[:4000]}, sleep=sleep)
                       .get("message_id", 0)))
    note = (f"✂️ 편집본 {len(pages)}장 나왔어요!" + ("  ☝️ 바로 위가 게시글 문구예요." if caption else "") + "\n"
            "고칠 게 있으면 이 메시지에 답장하거나 \"수정 …\"으로 보내 주세요.\n"
            "예) 2번 글씨 위로 / 3번 빼 줘 / 전부 검은 상자로 / 1번 멘트 더 웃기게")
    if notes:
        note += "\n\n" + "\n".join(notes)
    ids.append(int(call(bot, "sendMessage", {"chat_id": bot.chat_id, "text": note[:4000]}, sleep=sleep)
                   .get("message_id", 0)))
    return [i for i in ids if i]


def make_bot(local: Path):
    from ggongbab.instagram.telegram_review import Bot, credentials
    token, chat = credentials(local)
    return Bot(token, chat, timeout=60) if token and chat else None


def main(argv=None, bot=None, model: Callable = ask_model, wait: Callable = wait_quiet,
         sleep: Callable = time.sleep) -> int:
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
        try:
            return make(job, args, bot, model, wait, say, sleep)
        except Exception:  # noqa: BLE001 - whatever broke, the owner hears of it and the log keeps the cause
            traceback.print_exc()
            data = read_job(job)
            if data.get("state") != "done":
                data["state"] = "failed"
                write_job(job, data)
            say("✂️ 편집하다 문제가 생겼어요. 기록은 남겨 뒀어요. 사진과 \"편집 멘트\"를 다시 보내 주시면 다시 해 볼게요.")
            return 1


def make(job: Path, args, bot, model: Callable, wait: Callable, say: Callable, sleep: Callable) -> int:
    data = read_job(job)
    if not args.revise:
        wait(job)
        data = read_job(job)
        data["state"] = "drawing"
        write_job(job, data)
    photos = Jobs.photos(job)
    if not photos:
        say("✂️ 편집할 사진을 못 받았어요. 사진을 보내고 이어서 \"편집 멘트\"를 보내 주세요.")
        data["state"] = "failed"
        write_job(job, data)
        return 1
    previous = data.get("plan") if args.revise else None
    if args.revise and not previous:
        say("✂️ 고칠 편집본을 찾지 못했어요.")
        return 1
    skel = None if args.revise else skeleton(data, len(photos))
    plan = model(job, photos, data.get("text", ""), previous, args.revise, skel)
    if plan is None:
        if args.revise:
            say("✂️ 이번 수정은 못 했어요. 조금 뒤에 다시 답장해 주세요.")
            return 1
        plan = plain(data, len(photos))
    pages, broken = draw(job, photos, plan)
    data = read_job(job)
    data.update(plan=plan, state="done")
    write_job(job, data)
    if args.dry or bot is None:
        print("POST_EDIT_DRAWN", *map(str, pages), flush=True)
        return 0
    notes = []
    kept = plan.get("verbatim") or []
    if kept and len(kept) >= len(plan["pages"]):
        notes.append("(이번엔 말투 다듬기가 안 돼서 쓰신 말 그대로 넣었어요. 답장으로 \"다듬어 줘\"라고 하면 다시 해 볼게요.)")
    elif kept:
        notes.append(f"({', '.join(map(str, kept))}번 장은 쓰신 말 그대로 넣었어요.)")
    if broken:
        notes.append(f"({', '.join(map(str, broken))}번 사진은 열 수 없어서 뺐어요.)")
    ids = send(bot, pages, plan.get("caption", ""), notes, sleep)
    data = read_job(job)
    data["replies"] = (data.get("replies") or []) + ids
    write_job(job, data)
    print("POST_EDIT_SENT", len(pages), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
