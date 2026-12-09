# -*- coding: utf-8 -*-
"""The radar's side of the photo posts (docs/POST_EDIT.md). Each post is a job folder
.local/post-edit/<time>-<id>/ (job.json and the photos, readable by this user only); the runner
(postedit/run.py) draws it, started at once in its own session.

How the owner's messages become posts (owner 2026-12-09):
- Photos are sent without words; they wait in the notes inbox ("loose" photos: the last LOOSE_MINUTES,
  newer than the last post and than the last "그냥 메시지예요").
- "편집 <words>" makes the loose photos one post. More "편집" texts while that post is still gathering
  (the runner waits for a pause) are its next paragraphs: one per photo in order, or, with one photo, more
  boxes on it. Inside one text, each line is one box. One that comes while the post is being drawn is
  added to it as a change; after the post was sent, "편집" without new photos only explains what to do.
- Words without "편집" after loose photos are held, and the bot asks with two buttons whether they are a
  post (pe:go) or a message for the ops agent (pe:no). Photos left without any words get the same question
  after NUDGE_SECONDS. A question nobody answers is a message after PENDING_MINUTES (its photos raise no
  more questions but still go with a later "편집").
- A reply to a result, or "수정 <words>", changes the newest post.
- A photo or album whose own caption starts with "편집" is a post at once (its album joins it).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

STATE = "post-edit"
TRIGGER = re.compile(r"^\s*편집\s*(?:해\s*줘|해\s*주세요|하기)?\s*[:：]?\s*")
CHANGE = re.compile(r"^\s*수정\s*(?:해\s*줘|해\s*주세요)?\s*[:：]?\s*")
MAX_PHOTOS = 20         # an Instagram carousel
LOOSE_MINUTES = 60      # photos without words this recent wait for the words of a post
RECENT_MINUTES = 10     # a "편집" text while a post this recent is being drawn is added to it
NUDGE_SECONDS = 90      # photos left without words this long: ask whether they are a post
PENDING_MINUTES = 10    # an unanswered question: the held words go to the ops agent
KEEP = 20               # job folders kept, oldest removed
RUNNER = Path(__file__).resolve().parent / "run.py"
LATE_ASK = ("주인이 멘트를 하나 더 보냈다: \"{text}\". 아직 멘트가 없는 다음 사진에 넣고, "
            "모든 사진에 멘트가 있으면 마지막 사진에 상자로 더해라. 나머지는 그대로 둬라.")


def is_edit(text: str) -> bool:
    return bool(TRIGGER.match(text or ""))


def strip(text: str) -> str:
    return TRIGGER.sub("", text or "", count=1).strip()


def is_change(text: str) -> bool:
    return bool(CHANGE.match(text or "")) and bool(CHANGE.sub("", text or "", count=1).strip())


def photo_ext(data: bytes) -> Optional[str]:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def write_private(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.replace(tmp, path)


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def read_job(job: Path) -> dict:
    return read_json(job / "job.json")


def write_job(job: Path, data: dict) -> None:
    write_private(job / "job.json", json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))


def launch(job: Path, revise: str = "", action: str = "") -> None:
    """The runner in its own session, so a radar restart does not stop an edit half way."""
    log = open(job / "run.log", "ab")
    subprocess.Popen([sys.executable, str(RUNNER), str(job), *(["--revise", revise] if revise else []),
                      *(["--action", action] if action else [])],
                     stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                     cwd=str(RUNNER.parents[2]))
    log.close()


class Jobs:
    def __init__(self, local: Path, now: Callable = time.time, start: Callable = launch):
        self.root, self.now, self.start = Path(local) / STATE, now, start

    # --- jobs -------------------------------------------------------------------------------------
    def jobs(self) -> list[Path]:
        return sorted(p for p in self.root.iterdir() if p.is_dir()) if self.root.exists() else []

    def newest(self) -> Optional[Path]:
        jobs = self.jobs()
        return jobs[-1] if jobs else None

    @staticmethod
    def photos(job: Path) -> list[Path]:
        return sorted(p for p in job.iterdir() if re.fullmatch(r"\d{12}\.(jpg|png|webp)", p.name))

    def new_job(self, texts: list[str], group: str = "", from_text: bool = False) -> Path:
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        job = self.root / f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(self.now()))}-{uuid.uuid4().hex[:6]}"
        job.mkdir(mode=0o700)
        texts = [t[:2000] for t in texts]
        write_job(job, {"texts": texts, "text": "\n\n".join(t for t in texts if t), "group": group or "",
                        "state": "collecting", "from_text": from_text, "created": self.now()})
        return job

    def open_for(self, group: str) -> Optional[Path]:
        for job in reversed(self.jobs()):
            data = read_job(job)
            if group and data.get("group") == group and data.get("state") == "collecting":
                return job
        return None

    def wants(self, caption: str, group: str) -> bool:
        return is_edit(caption) or self.open_for(group) is not None

    def take_photo(self, data: bytes, caption: str, group: str, message_id: int) -> str:
        """A photo with a "편집" caption: "started" (its album joins it: "added"); "" when it is not kept."""
        ext = photo_ext(data or b"")
        if is_edit(caption):
            job = self.new_job([strip(caption)], group)
            if ext:
                write_private(job / f"{int(message_id):012d}.{ext}", data)
            self.clear_pending()
            self.prune()
            self.start(job)
            return "started"
        job = self.open_for(group)
        if job is None or not ext or len(self.photos(job)) >= MAX_PHOTOS:
            return ""
        write_private(job / f"{int(message_id):012d}.{ext}", data)
        return "added"

    def from_loose(self, texts: list[str], loose: list) -> Path:
        job = self.new_job(texts, from_text=True)
        for i, path in enumerate(loose[:MAX_PHOTOS]):
            data = Path(path).read_bytes()
            ext = photo_ext(data)
            if ext:
                write_private(job / f"{i:012d}.{ext}", data)
        self.clear_pending()
        self.prune()
        self.start(job)
        return job

    def replied(self, reply_to: Optional[int]) -> Optional[Path]:
        if not reply_to:
            return None
        for job in reversed(self.jobs()):
            if int(reply_to) in (read_job(job).get("replies") or []):
                return job
        return None

    def take_text(self, text: str, reply_to: Optional[int], loose: list) -> str:
        """What a text does to the posts: "started" (a new post from the loose photos), "added" (the next
        paragraph of the post still gathering), "late" (a paragraph after it stopped gathering: added as a
        change), "changed" (a reply to a result or "수정 ..."), "nophotos" ("편집" with nothing to edit), or ""
        (not about a post)."""
        if is_edit(text):
            words = strip(text)
            if loose:
                self.from_loose([words], loose)
                return "started"
            job = self.newest()
            data = read_job(job) if job else {}
            if job and words and data.get("state") == "collecting":
                data["texts"] = (data.get("texts") or []) + [words[:2000]]
                data["text"] = "\n\n".join(t for t in data["texts"] if t)
                write_job(job, data)
                return "added"
            target = self.replied(reply_to)
            if target and words:
                self.start(target, words)
                return "changed"
            if job and words and data.get("state") == "drawing" \
                    and self.now() - float(data.get("created") or 0) <= RECENT_MINUTES * 60:
                self.start(job, LATE_ASK.format(text=words))
                return "late"
            return "nophotos"
        target = self.replied(reply_to)
        if target and text.strip():
            self.start(target, text.strip())
            return "changed"
        if is_change(text) and self.newest():
            self.start(self.newest(), CHANGE.sub("", text, count=1).strip())
            return "changed"
        return ""

    def act(self, name: str, action: str) -> Optional[Path]:
        """A button under a result (postedit/run.py ACTION) for the job `name`; None when it is gone."""
        job = self.root / name
        if not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{6}", name) or not (job / "job.json").is_file():
            return None
        self.start(job, "", action)
        return job

    def recent_done(self, hours: float = 3) -> Optional[Path]:
        """The newest post if it was finished in the last `hours` (the settings offer to redraw it)."""
        job = self.newest()
        data = read_job(job) if job else {}
        if job and data.get("state") == "done" and self.now() - float(data.get("created") or 0) <= hours * 3600:
            return job
        return None

    def since_last_job(self) -> float:
        job = self.newest()
        return float(read_job(job).get("created") or 0) if job else 0.0

    def cutoff(self) -> float:
        """Loose photos are newer than this: the last post, or the last "그냥 메시지예요"."""
        return max(self.since_last_job(), float(self.state().get("dismissed_at") or 0))

    # --- the question for words without "편집" ------------------------------------------------------
    def state(self) -> dict:
        return read_json(self.root / "state.json")

    def save_state(self, data: dict) -> None:
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_private(self.root / "state.json", json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def pending(self) -> Optional[dict]:
        return self.state().get("pending") or None

    def clear_pending(self) -> None:
        data = self.state()
        if data.get("pending"):
            data["pending"] = None
            self.save_state(data)

    def hold(self, text: str, loose: list) -> str:
        """Words without "편집" after loose photos: "ask" (a new question to send), "held" (added to the open
        question), or "" (no loose photos: an ordinary message)."""
        if not loose:
            return ""
        data = self.state()
        if data.get("pending"):
            data["pending"]["texts"].append(text[:2000])
            self.save_state(data)
            return "held"
        data["pending"] = {"id": uuid.uuid4().hex[:12], "texts": [text[:2000]], "created": self.now()}
        self.save_state(data)
        return "ask"

    def nudge(self, loose_times: list[float]) -> str:
        """Photos left without words for NUDGE_SECONDS: the id of a new question, once for those photos."""
        if not loose_times:
            return ""
        data = self.state()
        newest = max(loose_times)
        if data.get("pending") or self.now() - newest < NUDGE_SECONDS or newest <= float(data.get("nudged") or 0):
            return ""
        data["pending"] = {"id": uuid.uuid4().hex[:12], "texts": [], "created": self.now()}
        data["nudged"] = newest
        self.save_state(data)
        return data["pending"]["id"]

    def set_question(self, message_id: int) -> None:
        data = self.state()
        if data.get("pending"):
            data["pending"]["message_id"] = int(message_id or 0)
            self.save_state(data)

    def decide(self, action: str, pid: str, loose: list) -> tuple[str, list]:
        """The owner's button: ("started", []) for a post, ("message", texts) for the ops agent, ("gone", [])
        when the question was already settled, ("nophotos", texts) when the photos are no longer there."""
        data = self.state()
        pending = data.get("pending") or {}
        if pending.get("id") != pid:
            return "gone", []
        texts = list(pending.get("texts") or [])
        if action == "go":
            if not loose:
                data["pending"] = None
                self.save_state(data)
                return "nophotos", texts
            self.from_loose(texts or [""], loose)
            return "started", []
        data.update(pending=None, dismissed_at=self.now())
        self.save_state(data)
        return "message", texts

    def quiet_before(self) -> float:
        """Loose photos up to this time raise no more questions (an unanswered one expired); "편집" still uses them."""
        return float(self.state().get("quiet_before") or 0)

    def expire(self) -> list:
        """An unanswered question after PENDING_MINUTES: its words go to the ops agent. The photos stay loose
        for a later "편집", without another question."""
        data = self.state()
        pending = data.get("pending") or {}
        if not pending or self.now() - float(pending.get("created") or 0) < PENDING_MINUTES * 60:
            return []
        data.update(pending=None, quiet_before=self.now())
        self.save_state(data)
        return list(pending.get("texts") or [])

    def prune(self) -> None:
        for old in self.jobs()[:-KEEP]:
            for f in old.rglob("*"):
                if f.is_file():
                    f.unlink()
            for d in sorted((p for p in old.rglob("*") if p.is_dir()), reverse=True):
                d.rmdir()
            old.rmdir()
