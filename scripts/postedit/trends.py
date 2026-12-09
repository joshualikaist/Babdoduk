#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""What is in fashion in Korean captions, for the post editor's words (owner 2026-12-09: "요즘 유행인거 조금
더 공부해야되는거같아").

inputs/postedit/trends.md is the studied baseline (committed). Once a week the radar starts a fresh study
(Sonnet with web search only) that writes .local/post-edit/trends.md; the newest of the two goes into
the prompt. The owner can ask for a study at once from /trend.

    python scripts/postedit/trends.py study        # study now and tell the owner on Telegram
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

ROOT = HERE.parents[2]
BASELINE = ROOT / "inputs" / "postedit" / "trends.md"
FRESH = "trends.md"                   # in .local/post-edit
TRIED = "trends-tried"                # the time of the last study attempt
EVERY_DAYS = 7
RETRY_HOURS = 6
MAX_CHARS = 4000
STUDY_TIMEOUT = 900

STUDY = """너는 한국 인스타그램 게시물 문구 담당이다. 오늘은 {today}. 웹 검색으로 지금(최근 1~2달) 한국 20대
대학생 SNS에서 실제로 쓰이는 유행어, 밈 문장 틀, 캡션 말투를 조사해서 게시물 사진 위 글씨와 게시글 문구에
바로 쓸 수 있게 정리해라. 음식·학식·캠퍼스 일상 게시물 기준이다.

참고로 지금 정리본은 이렇다 (새 자료로 고치고, 한물간 건 '쓰지 말 것'으로 옮겨라):
<<<
{current}
>>>

형식 (마크다운, 3500자 이내, 아래 제목 그대로):
# 요즘 캡션 유행 정리 ({today} 조사)
## 지금 쓰기 좋은 말   (15~25개, "말 (뜻): 예문")
## 문장 틀 (○○만 바꿔 쓰기)   (10~16개)
## 쓰지 말 것   (한물간 말, 비속어, 혐오·비하·정치·참사 밈, 체형 언급: 금지)
## 구조   (상자·본문 문구 구성, 해시태그 수)
## 말투 예 (학식 오므라이스, 줄 김, 맛있음)   (킹받는, 밈, 감성, 담백, 귀여운, 시크 각 한 줄)
출처: (날짜와 매체 이름만 한 줄)

- 날짜를 확인한 자료만 근거로 써라. 근거를 못 찾은 말은 넣지 마라.
- 정리표만 출력해라. 앞뒤 인사나 설명은 쓰지 마라."""


def guide(root: Path) -> str:
    """The newest guide: the weekly study's, else the committed baseline (at most MAX_CHARS)."""
    for path in (Path(root) / FRESH, BASELINE):
        try:
            text = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text:
            return text[:MAX_CHARS]
    return ""


def studied_at(root: Path) -> float:
    """When the guide in use was made (the fresh file's time, else 0)."""
    try:
        return (Path(root) / FRESH).stat().st_mtime
    except OSError:
        return 0.0


def due(root: Path, now: float) -> bool:
    """A week since the last study, and no attempt in the last RETRY_HOURS."""
    if now - studied_at(root) < EVERY_DAYS * 86400:
        return False
    try:
        tried = float((Path(root) / TRIED).read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        tried = 0.0
    return now - tried >= RETRY_HOURS * 3600


def launch(root: Path, now: float, notify: bool = False) -> None:
    """The study in its own session (it takes minutes); the attempt is recorded first."""
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    (root / TRIED).write_text(str(now), encoding="utf-8")
    log = open(root / "trends.log", "ab")
    subprocess.Popen([sys.executable, str(HERE), "study", "--root", str(root), *(["--notify"] if notify else [])],
                     stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                     cwd=str(ROOT))
    log.close()


def valid(text: str) -> bool:
    """A real guide: the expected headings, Korean, a sane length."""
    return 600 <= len(text) <= 8000 and "## 지금 쓰기 좋은 말" in text and "## 쓰지 말 것" in text \
        and len(re.findall(r"[가-힣]", text)) > 300


def study(root: Path, run: Callable = subprocess.run, today: Optional[str] = None) -> Optional[str]:
    """Ask the model (web search and fetch only) for a new guide; write it when it looks right."""
    from postedit.run import CLAUDE, TOKEN_FILE
    today = today or time.strftime("%Y-%m-%d")
    env = dict(os.environ)
    if TOKEN_FILE.is_file() and TOKEN_FILE.stat().st_size:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = TOKEN_FILE.read_text(encoding="utf-8").strip()
    prompt = STUDY.format(today=today, current=guide(root) or "(없음)")
    try:
        done = run([CLAUDE, "-p", prompt, "--model", "sonnet", "--allowedTools", "WebSearch,WebFetch",
                    "--max-turns", "40", "--output-format", "json"],
                   cwd=str(root), env=env, capture_output=True, text=True, timeout=STUDY_TIMEOUT)
        text = (json.loads(done.stdout or "{}").get("result") or "").strip()
    except (OSError, subprocess.TimeoutExpired, ValueError):
        text = ""
    start = text.find("# 요즘 캡션 유행 정리")
    text = text[start:].strip() if start >= 0 else text
    if not valid(text):
        print("POST_EDIT_TRENDS_FAILED", flush=True)
        return None
    target = Path(root) / FRESH
    tmp = target.with_suffix(".tmp")
    tmp.write_text(text[:MAX_CHARS] + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, target)
    print("POST_EDIT_TRENDS_DONE", flush=True)
    return text


def summary(text: str, lines: int = 12) -> str:
    """The first entries of "지금 쓰기 좋은 말", for the owner."""
    part = (text or "").split("## 지금 쓰기 좋은 말", 1)[-1].split("\n## ", 1)[0]
    return "\n".join([l.strip() for l in part.splitlines() if l.strip().startswith("-")][:lines])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=["study"])
    parser.add_argument("--root", type=Path, default=ROOT / ".local" / "post-edit")
    parser.add_argument("--notify", action="store_true", help="tell the owner how it went")
    args = parser.parse_args(argv)
    args.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(args.root / "trends.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # one study at a time
        except OSError:
            return 0
        text = study(args.root)
    if args.notify:
        from postedit.run import make_bot
        bot = make_bot(args.root.parent)
        if bot is not None:
            try:
                bot.say(f"📚 요즘 유행 새로 공부했어요! 다음 게시물부터 반영돼요.\n\n{summary(text)}" if text else
                        "📚 이번 유행 공부는 실패했어요. 쓰던 정리본을 그대로 써요. 나중에 /trend 에서 다시 눌러 주세요.")
            except RuntimeError:
                print("POST_EDIT_TELEGRAM_FAILED", flush=True)
    return 0 if text else 1


if __name__ == "__main__":
    raise SystemExit(main())
