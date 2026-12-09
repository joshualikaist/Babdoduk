#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the owner's photo post from one job folder and send it back on Telegram (docs/POST_EDIT.md).

    python scripts/postedit/run.py .local/post-edit/<job>                    # a new post
    python scripts/postedit/run.py .local/post-edit/<job> --revise "2번 글씨 위로"
    python scripts/postedit/run.py .local/post-edit/<job> --action looks      # a button under the result
    python scripts/postedit/run.py <job> --dry                                 # draw only, send nothing

The owner's messages fix the shape when they can (`skeleton`): each "편집" text (or each paragraph of a
single one) is one photo in order, each line is one box, and with one photo every line is a box on it.
[Bracketed] words are orders for the look ("[노랑 상자, 손글씨, 네온]"), never box text. A light model
(Sonnet, low effort) rewords each box in the saved tone (style.TONE_RULES, "킹받는" by default, owner
2026-12-09) with the studied trend guide (trends.py), and picks the height and the crop centre. When the
shape is not fixed, it also spreads the words over the photos. It keeps to what the owner wrote: no new
times, places, numbers or names. Without the model the owner's words go on as written, and the result
says so.

The look of a page is, from weakest to strongest: the owner's saved settings when the post was made
(plan "base", from /font /style /tone /sign), the bracketed orders ("orders"), the model's post style
("style", only when asked) and its page style. The buttons under a result (`ACTIONS`) redraw from the
saved plan; every change keeps the plan before it for ↩️.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import json
import os
import re
import subprocess
import sys
import time
import traceback
from datetime import date
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))

from postedit import fonts  # noqa: E402
from postedit import style as S  # noqa: E402
from postedit import trends as T  # noqa: E402
from postedit.jobs import MAX_PHOTOS, read_job, write_job, Jobs  # noqa: E402
from postedit.render import font_sheet, render, render_cover, sheet, taken  # noqa: E402

ROOT = HERE.parents[2]
CLAUDE = os.environ.get("POST_EDIT_CLAUDE", str(Path.home() / ".local/bin/claude"))
TOKEN_FILE = Path.home() / ".config/babdoduk/credentials/claude-oauth-token"
QUIET_SECONDS = 8           # an album has arrived when nothing came for this long
TEXT_QUIET_SECONDS = 30     # a post started by a "편집" text: time to type the next one
MAX_WAIT = 300
MAX_BOXES = 4
MODEL_TIMEOUT = 300
MAX_HISTORY = 10
LINE_CHARS = {"s": 18, "m": 14, "l": 11, "xl": 9}
ACTION = re.compile(r"(looks|fonts|story|file|captions|undo|restyle|retone|cover|pick|font)(?::(\d{1,2}))?")

PROMPT = """너는 인스타그램 게시물 편집을 돕는다. 결과는 사진 위에 상자를 놓고 그 위에 글씨를 얹은 게시물이다 (인스타 글씨 도구처럼).
사진 {n}장 (Read 도구로 직접 보고 판단해라):
{photos}

주인이 쓴 멘트 전체:
<<<
{text}
>>>
{orders}{shape}
말투: {tone}
{trends}
규칙
- 사실은 주인 멘트에 있는 것만. 시간·장소·숫자·이름·가격을 새로 지어내지 마라. 멘트가 없으면 사실 주장이 없는 짧은 감탄만.
- 상자 하나는 1~2줄 (많아야 3줄), 한 줄은 {chars}자 안팎 (글씨가 크다). 상자 안 줄바꿈은 \\n.
- 펀치라인 한두 단어는 *별표*로 감싸면 강조색이 된다. 상자마다 많아야 한 곳.
- 이모지는 상자 하나에 0~1개, 문장 끝에만. 없어도 된다.
- at: 상자 묶음의 세로 중심 (0.15 위 ~ 0.85 아래). 얼굴이나 음식의 핵심을 가리지 않는 곳.
- fx, fy: 사진 속 주인공(얼굴이나 음식)의 중심 (0~1, 왼쪽 위가 0). 자를 때 이 점이 남는다.
- caption: 인스타 게시글 본문 제안. 같은 말투로 1~3줄, 마지막 줄은 고르기 질문도 좋다, 끝에 해시태그 3~5개.
- cover: 표지에 크게 넣을 한 줄 제목 (6~14자, 같은 말투).
- 꾸미기(style)는 주인이 [ ] 주문이나 수정 요청으로 말한 것만 아래 값으로 넣어라. 말이 없으면 빈 {{}}로 둬라 (주인이 정해 둔 모양을 쓴다).
  게시물 전체는 맨 위 "style", 한 장만 다르면 그 장의 "style". 단, 사진이 아주 밝거나 어지러워 지금 상자가 안 읽힐 것 같으면 그 장만 box를 바꿔도 된다.
  지금 모양: {current}
  고를 수 있는 값:
{catalog}
{revision}
마지막에 JSON 하나만 출력: {{"style":{{}},"pages":[{{"photo":1,"blocks":["첫 상자\\n둘째 줄","둘째 상자"],"at":0.62,"fx":0.5,"fy":0.5,"style":{{}}}}],"caption":"...","cover":"..."}}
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
요청한 것만 바꾸고 나머지(글씨, 위치, style 값, 게시글 문구)는 그대로 다시 써라. "2번"은 지난 결과의 두 번째 장이다.
"글씨 더 크게"는 size를 한 단계 올리는 것, "글씨체 바꿔"는 font, "상자 색"은 box, "필터"는 filter다.
"""

CAPTIONS = """인스타그램 게시글 문구를 3가지로 써라. 게시물 사진 위 글씨는 이렇다 (장 순서대로):
{boxes}
주인이 쓴 멘트: <<<{text}>>>
말투: {tone}
{trends}
- 사실은 위 글씨와 멘트에 있는 것만. 시간·장소·숫자·이름·가격을 새로 지어내지 마라.
- 셋은 결이 달라야 한다: 1) 짧고 센 한 줄 2) 2~3줄 일기체 3) 고르기 질문으로 끝나 댓글을 부르는 것.
- 각각 끝에 해시태그 3~5개.
마지막에 JSON 하나만 출력: {{"captions":["...","...","..."]}}
"""


# --- the shape of the post --------------------------------------------------------------------------
def lines(text: str) -> list[str]:
    """One box per line; lines beyond MAX_BOXES join the last box."""
    out = [l.strip() for l in (text or "").splitlines() if l.strip()]
    return out[:MAX_BOXES - 1] + ["\n".join(out[MAX_BOXES - 1:])] if len(out) > MAX_BOXES else out


def units(data: dict) -> list[str]:
    """Several "편집" texts: one each. One text: its paragraphs (split by blank lines). Orders left out."""
    texts = [S.orders(t)[0] for t in (data.get("texts") or [])]
    texts = [t for t in texts if t.strip()]
    if len(data.get("texts") or []) >= 2:
        return texts
    text = texts[0] if texts else S.orders(data.get("text", ""))[0]
    return [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def order_list(data: dict) -> list[str]:
    texts = data.get("texts") or [data.get("text", "")]
    return [o for t in texts for o in S.orders(t)[1]]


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


def page_style(value) -> dict:
    """A page's own look: a dict of style values, or (older plans, the model's habit) a box name."""
    if isinstance(value, str):
        return {"box": value} if value in S.BOXES else {}
    return {k: v for k, v in S.clean(value).items() if k != "tone" and v != ""}


def page(photo: int, blocks: list, style=None, at: float = 0.62, fx=None, fy=None) -> dict:
    return {"photo": photo, "blocks": blocks, "style": page_style(style), "at": at, "fx": fx, "fy": fy}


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
    return {"pages": pages, "caption": "", "cover": "", "style": {}, "verbatim": list(range(1, len(pages) + 1))}


def styled(plan: dict, p: dict) -> dict:
    """The full look of one page (see the module's docstring for the order)."""
    return S.merge(plan.get("base") or {}, plan.get("orders") or {}, plan.get("style") or {},
                   page_style(p.get("style")))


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
    """Only what the renderer can draw: known photos, at most MAX_BOXES boxes of 80 characters, known
    style values. With a fixed shape, the photos and box counts are the owner's whatever the model returned."""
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
        pages.append(page(photo, blocks, raw.get("style"), min(0.85, max(0.15, at)),
                          _unit(raw.get("fx")), _unit(raw.get("fy"))))
    caption = str(plan.get("caption") or "")[:2000]
    extra = {"caption": caption, "cover": str(plan.get("cover") or "").strip()[:30],
             "style": {k: v for k, v in S.clean(plan.get("style")).items() if v != ""}}
    if skel:
        if len(pages) != len(skel):
            return {"pages": [page(s["photo"], s["boxes"]) for s in skel], **extra,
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
        return {"pages": merged, **extra, "verbatim": verbatim}
    return {"pages": pages[:MAX_PHOTOS], **extra, "verbatim": []} if pages else None


def claude(prompt: str, cwd: Path, run: Callable = subprocess.run, turns: int = 25) -> Optional[str]:
    """The model's answer (None when it could not be asked)."""
    env = dict(os.environ)
    if TOKEN_FILE.is_file() and TOKEN_FILE.stat().st_size:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = TOKEN_FILE.read_text(encoding="utf-8").strip()
    try:
        done = run([CLAUDE, "-p", prompt, "--model", "sonnet", "--effort", "low", "--allowedTools", "Read",
                    "--max-turns", str(turns), "--output-format", "json"],
                   cwd=str(cwd), env=env, capture_output=True, text=True, timeout=MODEL_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        print("POST_EDIT_MODEL_FAILED timeout", flush=True)
        return None
    try:
        return json.loads(done.stdout or "{}").get("result") or ""
    except ValueError:
        print(f"POST_EDIT_MODEL_FAILED exit={done.returncode}", flush=True)
        return ""


def tone_lines(look: dict, root: Path) -> tuple[str, str]:
    """The tone's rule and the trend guide for it ("그대로" needs no guide)."""
    tone = look.get("tone") or "킹받는"
    guide = "" if tone == "그대로" else T.guide(root)
    trends = f"요즘 유행 정리 (어울릴 때만 골라 쓰고 억지로 넣지 마라. '쓰지 말 것'은 절대 쓰지 마라):\n<<<\n{guide}\n>>>\n" if guide else ""
    return S.TONE_RULES.get(tone, S.TONE_RULES["킹받는"]), trends


def short(look: dict) -> str:
    font = fonts.BY_KEY.get(look["font"], fonts.SYSTEM_FONT)
    effects = ",".join(look["effects"]) or "없음"
    return (f"font={font.key}({font.name}) size={look['size']} box={look['box']} shape={look['shape']} "
            f"mode={look['mode']} align={look['align']} filter={look['filter']} effects={effects} "
            f"datestamp={str(look['datestamp']).lower()} text={look['text'] or '상자에 맞게'}")


def for_model(plan: dict) -> dict:
    """The parts of a plan the model rewrites."""
    return {k: plan.get(k) for k in ("style", "pages", "caption", "cover")}


def ask_model(job: Path, photos: list[Path], text: str, previous: Optional[dict], ask: str,
              skel: Optional[list] = None, look: Optional[dict] = None, run: Callable = subprocess.run) -> Optional[dict]:
    look = look or {}
    current = S.merge(look.get("base") or {}, look.get("orders") or {}, (previous or {}).get("style") or {})
    listing = "\n".join(f"{i}. {p}" for i, p in enumerate(photos, 1))
    if ask:
        shape = ""
        revision = REVISION.format(previous=json.dumps(for_model(previous or {}), ensure_ascii=False), ask=ask)
    else:
        shape = FIXED.format(skeleton="\n".join(f"{s['photo']}번 사진: {json.dumps(s['boxes'], ensure_ascii=False)}"
                                                for s in skel)) if skel else FREE
        revision = ""
    wanted = look.get("order_text") or []
    orders = (f"꾸미기 주문 (상자에 넣지 마라): {'; '.join(wanted)}\n읽은 결과: "
              f"{json.dumps(look.get('orders') or {}, ensure_ascii=False)}\n") if wanted else ""
    tone, trends = tone_lines(current, job.parent)
    prompt = PROMPT.format(n=len(photos), photos=listing, text=text or "(없음)", orders=orders, shape=shape,
                           tone=tone, trends=trends, chars=LINE_CHARS[current["size"]], current=short(current),
                           catalog=S.catalog(), revision=revision)
    result = claude(prompt, job, run)
    if result is None:
        return None
    plan = checked(first_json(result), len(photos), None if ask else skel)
    if plan is None:
        print("POST_EDIT_MODEL_FAILED no plan", flush=True)
    return plan


def ask_captions(job: Path, plan: dict, text: str, run: Callable = subprocess.run) -> list[str]:
    look = styled(plan, plan["pages"][0] if plan.get("pages") else {})
    tone, trends = tone_lines(look, job.parent)
    boxes = "\n".join(f"{i}번: {' / '.join(p['blocks'])}" for i, p in enumerate(plan.get("pages") or [], 1))
    result = claude(CAPTIONS.format(boxes=boxes, text=text or "(없음)", tone=tone, trends=trends), job, run, turns=3)
    found = first_json(result or "") or {}
    return [str(c).strip()[:2000] for c in (found.get("captions") or []) if str(c).strip()][:3]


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


def cover_title(plan: dict) -> str:
    if plan.get("cover"):
        return plan["cover"]
    first = next((b for p in plan.get("pages") or [] for b in p.get("blocks") or []), "")
    return first.split("\n")[0] or "오늘의 기록"


def draw(job: Path, photos: list[Path], plan: dict, folder: str = "out",
         ratio: Optional[str] = None) -> tuple[list[Path], list[int]]:
    """The pages (the cover first when it is on), and the photo numbers that could not be opened (left out)."""
    out = job / folder
    out.mkdir(mode=0o700, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    created = read_job(job).get("created")
    made = date.fromtimestamp(float(created)) if created else None
    pages, broken = [], []

    def look(p: dict) -> dict:
        st = styled(plan, p)
        return st | {"ratio": ratio} if ratio else st
    if plan.get("cover_on") and plan.get("pages"):
        try:
            pics = [photos[p["photo"] - 1] for p in plan["pages"]][:4]
            pages.append(render_cover(pics, cover_title(plan), look(plan["pages"][0]), out / "01.jpg", when=made))
        except (OSError, ValueError, SyntaxError):
            pass
    for p in plan["pages"]:
        photo = photos[p["photo"] - 1]
        focus = (p["fx"], p["fy"]) if p.get("fx") is not None and p.get("fy") is not None else None
        try:
            pages.append(render(photo, p["blocks"], look(p), p["at"], out / f"{len(pages) + 1:02d}.jpg",
                                focus=focus, when=taken(photo) or made))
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


def buttons(name: str, plan: dict) -> dict:
    """The buttons under a result: every one redraws from the saved plan (`ACTION`)."""
    def b(text, act):
        return {"text": text, "callback_data": f"pv:{act}:{name}"}
    return {"inline_keyboard": [
        [b("🎨 다른 스타일 6개", "looks"), b("🔤 글씨체 바꾸기", "fonts")],
        [b("📱 스토리용 9:16", "story"), b("📁 원본 화질 파일", "file")],
        [b("📰 표지 빼기" if plan.get("cover_on") else "📰 표지 한 장 추가", "cover"), b("💬 게시글 문구 3개 더", "captions")],
        [b("↩️ 되돌리기", "undo")],
    ]}


def album(bot, pages: list[Path], sleep: Callable, kind: str = "photo") -> list[int]:
    """The pages in albums of ten (photos, or documents: no Telegram compression)."""
    ids = []
    for start in range(0, len(pages), 10):
        chunk = pages[start:start + 10]
        if len(chunk) == 1:
            method = "sendPhoto" if kind == "photo" else "sendDocument"
            result = call(bot, method, {"chat_id": bot.chat_id}, {kind: (chunk[0].name, "image/jpeg", chunk[0].read_bytes())}, sleep)
            ids.append(int(result.get("message_id", 0)))
        else:
            media = [{"type": kind, "media": f"attach://p{i}"} for i in range(len(chunk))]
            files = {f"p{i}": (p.name, "image/jpeg", p.read_bytes()) for i, p in enumerate(chunk)}
            result = call(bot, "sendMediaGroup", {"chat_id": bot.chat_id, "media": media}, files, sleep)
            ids += [int(m.get("message_id", 0)) for m in (result if isinstance(result, list) else [])]
    return ids


def message(bot, text: str, sleep: Callable, markup: Optional[dict] = None) -> int:
    payload = {"chat_id": bot.chat_id, "text": text[:4000]}
    if markup:
        payload["reply_markup"] = markup
    return int(call(bot, "sendMessage", payload, sleep=sleep).get("message_id", 0))


def send(bot, pages: list[Path], caption: str, notes: list[str], sleep: Callable = time.sleep,
         name: str = "", plan: Optional[dict] = None, head: str = "") -> list[int]:
    """The album(s), the post text on its own (one tap copies it), then the note with the buttons; the ids
    of every message, for a reply later."""
    ids = album(bot, pages, sleep)
    if caption:
        ids.append(message(bot, caption, sleep))
    note = (head or f"✂️ 편집본 {len(pages)}장 나왔어요!") + ("  ☝️ 바로 위가 게시글 문구예요." if caption else "") + "\n" + \
        ("고칠 게 있으면 이 메시지에 답장하거나 \"수정 …\"으로 보내 주세요.\n"
         "예) 2번 글씨 위로 / 전부 노랑 상자로 / 글씨 더 크게 / 1번 멘트 더 웃기게")
    if notes:
        note += "\n\n" + "\n".join(notes)
    ids.append(message(bot, note, sleep, buttons(name, plan or {}) if name else None))
    return [i for i in ids if i]


def make_bot(local: Path):
    from ggongbab.instagram.telegram_review import Bot, credentials
    token, chat = credentials(local)
    return Bot(token, chat, timeout=60) if token and chat else None


def main(argv=None, bot=None, model: Callable = ask_model, wait: Callable = wait_quiet,
         sleep: Callable = time.sleep, captions: Callable = ask_captions) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("job", type=Path)
    parser.add_argument("--revise", default="")
    parser.add_argument("--action", default="")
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
            if args.action:
                return act(job, args.action, bot, model, say, sleep, captions)
            return make(job, args, bot, model, wait, say, sleep)
        except Exception:  # noqa: BLE001 - whatever broke, the owner hears of it and the log keeps the cause
            traceback.print_exc()
            data = read_job(job)
            if data.get("state") != "done":
                data["state"] = "failed"
                write_job(job, data)
            say("✂️ 편집하다 문제가 생겼어요. 기록은 남겨 뒀어요. "
                + ("버튼을 한 번 더 눌러 보거나 " if args.action or args.revise else "")
                + "사진과 \"편집 멘트\"를 다시 보내 주시면 다시 해 볼게요.")
            return 1


def notes_for(plan: dict, broken: list[int]) -> list[str]:
    notes = []
    kept = plan.get("verbatim") or []
    if kept and len(kept) >= len(plan["pages"]):
        notes.append("(이번엔 말투 다듬기가 안 돼서 쓰신 말 그대로 넣었어요. 답장으로 \"다듬어 줘\"라고 하면 다시 해 볼게요.)")
    elif kept:
        notes.append(f"({', '.join(map(str, kept))}번 장은 쓰신 말 그대로 넣었어요.)")
    if broken:
        notes.append(f"({', '.join(map(str, broken))}번 사진은 열 수 없어서 뺐어요.)")
    return notes


def remember(job: Path, ids: list[int]) -> None:
    data = read_job(job)
    data["replies"] = (data.get("replies") or []) + ids
    write_job(job, data)


def carry(previous: dict, plan: dict) -> dict:
    """A change keeps the post's saved look, its orders and cover, and a look the model did not restate."""
    plan = dict(plan)
    plan["base"], plan["orders"] = previous.get("base") or {}, previous.get("orders") or {}
    plan["cover_on"] = bool(previous.get("cover_on"))
    if not plan.get("style"):
        plan["style"] = previous.get("style") or {}
    old = previous.get("pages") or []
    if len(old) == len(plan["pages"]):
        plan["pages"] = [p if p.get("style") else p | {"style": page_style(o.get("style"))} for p, o in zip(plan["pages"], old)]
    if not plan.get("caption"):
        plan["caption"] = previous.get("caption", "")
    plan["cover"] = plan.get("cover") or previous.get("cover", "")
    return plan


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
    if previous:
        look = {"base": previous.get("base") or {}, "orders": previous.get("orders") or {}}
    else:
        base = S.load_settings(job.parent)
        wanted = order_list(data)
        look = {"base": base, "orders": S.parse_order(" ".join(wanted), base), "order_text": wanted}
    skel = None if args.revise else skeleton(data, len(photos))
    text = "\n\n".join(units(data))
    plan = model(job, photos, text, previous, args.revise, skel, look)
    if plan is None:
        if args.revise:
            say("✂️ 이번 수정은 못 했어요. 조금 뒤에 다시 답장해 주세요.")
            return 1
        plan = plain(data, len(photos))
    if previous:
        plan = carry(previous, plan)
    else:
        plan["base"], plan["orders"] = look["base"], look["orders"]
    pages, broken = draw(job, photos, plan)
    data = read_job(job)
    if previous:
        data["history"] = ((data.get("history") or []) + [previous])[-MAX_HISTORY:]
    data.update(plan=plan, state="done")
    write_job(job, data)
    if args.dry or bot is None:
        print("POST_EDIT_DRAWN", *map(str, pages), flush=True)
        return 0
    caption = plan.get("caption", "") if not previous or plan.get("caption") != previous.get("caption") else ""
    ids = send(bot, pages, caption, notes_for(plan, broken), sleep, job.name, plan,
               head=f"✂️ 고친 편집본 {len(pages)}장이에요!" if previous else "")
    remember(job, ids)
    print("POST_EDIT_SENT", len(pages), flush=True)
    return 0


# --- the buttons under a result -----------------------------------------------------------------------
def act(job: Path, action: str, bot, model: Callable, say: Callable, sleep: Callable, captions: Callable) -> int:
    match = ACTION.fullmatch(action or "")
    data = read_job(job)
    plan = data.get("plan")
    photos = Jobs.photos(job)
    if not match or not plan or not photos:
        say("✂️ 이 게시물의 편집본을 찾지 못했어요. 사진과 \"편집 멘트\"를 다시 보내 주세요.")
        return 1
    name, arg = match.group(1), int(match.group(2) or 0)
    if name == "looks":
        return looks(job, plan, photos, bot, sleep)
    if name == "fonts":
        first = next((b for p in plan["pages"] for b in p["blocks"]), "")
        out = font_sheet(first, job / "fonts.jpg", styled(plan, plan["pages"][0])["font"])
        result = call(bot, "sendPhoto", {"chat_id": bot.chat_id, "caption": "🔤 글씨체를 골라 주세요. 번호를 누르면 이 게시물 전체를 그 글씨체로 다시 만들어요.",
                                         "reply_markup": S.font_keyboard(styled(plan, plan["pages"][0])["font"], "pv:font:", job.name)},
                      {"photo": ("fonts.jpg", "image/jpeg", out.read_bytes())}, sleep)
        remember(job, [int(result.get("message_id", 0))])
        return 0
    if name == "story":
        pages, _ = draw(job, photos, plan, folder="story", ratio="9:16")
        ids = album(bot, pages, sleep)
        ids.append(message(bot, f"📱 스토리용 9:16 {len(pages)}장이에요. (게시물용은 위에 그대로 있어요)", sleep))
        remember(job, ids)
        return 0
    if name == "file":
        pages = sorted((job / "out").glob("*.jpg"))
        if not pages:
            pages, _ = draw(job, photos, plan)
        ids = album(bot, pages, sleep, kind="document")
        ids.append(message(bot, "📁 원본 화질 파일이에요. 파일을 열어 저장해서 올리면 화질이 덜 깨져요.", sleep))
        remember(job, ids)
        return 0
    if name == "captions":
        found = captions(job, plan, "\n\n".join(units(data)))
        if not found:
            say("💬 이번엔 문구를 못 받았어요. 조금 뒤에 다시 눌러 주세요.")
            return 1
        ids = [message(bot, c, sleep) for c in found]
        ids.append(message(bot, f"💬 게시글 문구 {len(found)}개 더 썼어요. 마음에 드는 걸 길게 눌러 복사하세요.", sleep))
        remember(job, ids)
        return 0
    if name == "undo":
        history = data.get("history") or []
        if not history:
            say("↩️ 더 되돌릴 버전이 없어요.")
            return 0
        return redraw(job, data, photos, history[-1], history[:-1], bot, sleep, "↩️ 바로 전 버전으로 되돌렸어요.")
    new = copy.deepcopy(plan)
    if name == "pick":
        if not 1 <= arg <= len(S.PRESETS):
            return 1
        preset = {k: v for k, v in S.PRESETS[arg - 1].items() if k != "name"}
        preset = {"datestamp": False, "text": "", "effects": []} | preset
        new["style"] = (new.get("style") or {}) | preset
        for p in new["pages"]:
            p["style"] = {k: v for k, v in page_style(p.get("style")).items() if k not in preset}
        head = f"🎨 '{S.PRESETS[arg - 1]['name']}'로 다시 만들었어요."
    elif name == "font":
        if not 1 <= arg <= len(fonts.ALL):
            return 1
        font = fonts.ALL[arg - 1]
        new["style"] = (new.get("style") or {}) | {"font": font.key}
        for p in new["pages"]:
            p["style"] = {k: v for k, v in page_style(p.get("style")).items() if k != "font"}
        head = f"🔤 {arg}. {font.name}(으)로 다시 만들었어요."
    elif name == "restyle":
        new["base"] = S.load_settings(job.parent)
        new["orders"], new["style"] = {}, {}
        for p in new["pages"]:
            p["style"] = {}
        head = "🔁 지금 정해 둔 모양으로 다시 만들었어요."
    elif name == "cover":
        new["cover_on"] = not plan.get("cover_on")
        head = "📰 맨 앞에 표지를 넣었어요." if new["cover_on"] else "📰 표지를 뺐어요."
    else:   # retone: the words again in the tone saved now
        tone = S.load_settings(job.parent).get("tone") or "킹받는"
        base = (plan.get("base") or {}) | {"tone": tone}
        changed = model(job, photos, "\n\n".join(units(data)), plan | {"base": base},
                        f"말투만 '{tone}'로 바꿔서 글씨와 게시글 문구를 다시 써라. 상자 수, 위치, 꾸미기는 그대로.",
                        None, {"base": base, "orders": plan.get("orders") or {}})
        if changed is None:
            say("🗣 이번엔 말투를 못 바꿨어요. 조금 뒤에 다시 눌러 주세요.")
            return 1
        new = carry(plan | {"base": base}, changed)
        return redraw(job, data, photos, new, (data.get("history") or []) + [plan], bot, sleep,
                      f"🗣 '{tone}' 말투로 다시 썼어요.", caption=new.get("caption", ""))
    return redraw(job, data, photos, new, (data.get("history") or []) + [plan], bot, sleep, head)


def redraw(job: Path, data: dict, photos: list[Path], plan: dict, history: list, bot, sleep: Callable,
           head: str, caption: str = "") -> int:
    pages, broken = draw(job, photos, plan)
    data = read_job(job)
    data.update(plan=plan, history=history[-MAX_HISTORY:], state="done")
    write_job(job, data)
    if bot is None:
        print("POST_EDIT_DRAWN", *map(str, pages), flush=True)
        return 0
    notes = notes_for({"pages": plan["pages"]}, broken) + ([] if caption else ["(게시글 문구는 그대로예요)"])
    remember(job, send(bot, pages, caption, notes, sleep, job.name, plan, head=head))
    return 0


def looks(job: Path, plan: dict, photos: list[Path], bot, sleep: Callable) -> int:
    """The first page in every ready-made look, side by side, with a button per look."""
    first = plan["pages"][0]
    folder = job / "looks"
    folder.mkdir(mode=0o700, exist_ok=True)
    focus = (first["fx"], first["fy"]) if first.get("fx") is not None and first.get("fy") is not None else None
    images, labels = [], []
    for i, preset in enumerate(S.PRESETS, 1):
        look = styled(plan, first) | {"datestamp": False, "text": "", "effects": []} | \
            {k: v for k, v in preset.items() if k != "name"}
        images.append(render(photos[first["photo"] - 1], first["blocks"], look, first["at"], folder / f"{i:02d}.jpg", focus=focus))
        labels.append(f"{i}. {preset['name']}")
    out = sheet(images, labels, folder / "sheet.jpg", columns=3)
    rows = [[{"text": labels[i], "callback_data": f"pv:pick:{i + 1}:{job.name}"} for i in range(n, min(n + 2, len(labels)))]
            for n in range(0, len(labels), 2)]
    result = call(bot, "sendPhoto", {"chat_id": bot.chat_id, "caption": "🎨 1번 장을 여섯 가지로 꾸며 봤어요. 고르면 게시물 전체를 그 모양으로 다시 만들어요.",
                                     "reply_markup": {"inline_keyboard": rows}},
                  {"photo": ("looks.jpg", "image/jpeg", out.read_bytes())}, sleep)
    remember(job, [int(result.get("message_id", 0))])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
