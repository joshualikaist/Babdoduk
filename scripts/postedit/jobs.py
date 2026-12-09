# -*- coding: utf-8 -*-
"""The radar's side of the photo posts (docs/POST_EDIT.md). A photo or album whose caption starts with
"편집" opens a job folder .local/post-edit/<time>-<id>/ (job.json, the photos as <message id>.<ext>, readable
by this user only) and starts the runner (postedit/run.py) at once; the runner waits until the album stops
arriving. Photos sent first without a caption and then a text "편집 ..." within LOOSE_MINUTES make a job too
(owner 2026-12-09: that is the usual way: photos, then the words; each "편집" text closes one post). A reply to a result, or a text that starts with "편집"
when no such photos wait (the newest job), asks for a change."""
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
TRIGGER = re.compile(r"^\s*편집\s*[:：]?\s*")
MAX_PHOTOS = 10         # one Instagram carousel / one Telegram album
LOOSE_MINUTES = 60       # photos without a caption this recent go with a following "편집" text
BURST_SECONDS = 120      # more "편집" texts this soon after the first are its next paragraphs
KEEP = 20               # job folders kept, oldest removed
RUNNER = Path(__file__).resolve().parent / "run.py"


def is_edit(text: str) -> bool:
    return bool(TRIGGER.match(text or ""))


def strip(text: str) -> str:
    return TRIGGER.sub("", text or "", count=1).strip()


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


def read_job(job: Path) -> dict:
    try:
        return json.loads((job / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_job(job: Path, data: dict) -> None:
    write_private(job / "job.json", json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))


def launch(job: Path, revise: str = "") -> None:
    """The runner in its own session, so a radar restart does not stop an edit half way."""
    log = open(job / "run.log", "ab")
    subprocess.Popen([sys.executable, str(RUNNER), str(job), *(["--revise", revise] if revise else [])],
                     stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                     cwd=str(RUNNER.parents[2]))
    log.close()


class Jobs:
    def __init__(self, local: Path, now: Callable = time.time, start: Callable = launch):
        self.root, self.now, self.start = Path(local) / STATE, now, start

    def jobs(self) -> list[Path]:
        return sorted(p for p in self.root.iterdir() if p.is_dir()) if self.root.exists() else []

    def open_for(self, group: str) -> Optional[Path]:
        for job in reversed(self.jobs()):
            data = read_job(job)
            if group and data.get("group") == group and data.get("state") == "collecting":
                return job
        return None

    def wants(self, caption: str, group: str) -> bool:
        return is_edit(caption) or self.open_for(group) is not None

    def new_job(self, text: str, group: str = "") -> Path:
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        job = self.root / f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(self.now()))}-{uuid.uuid4().hex[:6]}"
        job.mkdir(mode=0o700)
        write_job(job, {"text": strip(text)[:2000], "group": group or "", "state": "collecting", "created": self.now()})
        return job

    def take_photo(self, data: bytes, caption: str, group: str, message_id: int) -> str:
        """"started" for a new job, "added" for one more photo of its album, "" when it is not kept."""
        ext = photo_ext(data or b"")
        if is_edit(caption):
            job = self.new_job(caption, group)
            if ext:
                write_private(job / f"{int(message_id):012d}.{ext}", data)
            self.prune()
            self.start(job)
            return "started"
        job = self.open_for(group)
        if job is None or not ext or len(self.photos(job)) >= MAX_PHOTOS:
            return ""
        write_private(job / f"{int(message_id):012d}.{ext}", data)
        return "added"

    @staticmethod
    def photos(job: Path) -> list[Path]:
        return sorted(p for p in job.iterdir() if re.fullmatch(r"\d{12}\.(jpg|png|webp)", p.name))

    def since_last_job(self) -> float:
        jobs = self.jobs()
        return float(read_job(jobs[-1]).get("created") or 0) if jobs else 0.0

    def take_text(self, text: str, reply_to: Optional[int], loose: Optional[list] = None) -> str:
        """"added" for one more "편집" paragraph right after the first (one per photo, in order), "changed" for a change to a result (a reply to one of its messages, or "편집 ..." for the newest
        job), "started" for "편집 ..." right after photos sent without a caption (`loose`: their paths, oldest
        first, newer than the last job), "" when the text is not about a post."""
        job = None
        if reply_to:
            for candidate in reversed(self.jobs()):
                if int(reply_to) in (read_job(candidate).get("replies") or []):
                    job = candidate
                    break
        if job is None and is_edit(text) and strip(text):
            newest = self.jobs()[-1] if self.jobs() else None
            data = read_job(newest) if newest else {}
            if data.get("state") == "collecting" and data.get("from_text") \
                    and self.now() - float(data.get("created") or 0) <= BURST_SECONDS:
                # "편집 A", "편집 B", "편집 C" sent one after another: one paragraph for each photo, in order
                data["texts"] = (data.get("texts") or [data.get("text", "")]) + [strip(text)[:2000]]
                data["text"] = "\n\n".join(data["texts"])
                write_job(newest, data)
                return "added"
        if job is None and is_edit(text) and loose:
            job = self.new_job(text)
            data = read_job(job)
            data.update(from_text=True, texts=[data["text"]])
            write_job(job, data)
            for i, path in enumerate(loose[:MAX_PHOTOS]):
                data = Path(path).read_bytes()
                ext = photo_ext(data)
                if ext:
                    write_private(job / f"{i:012d}.{ext}", data)
            self.prune()
            self.start(job)
            return "started"
        if job is None and is_edit(text) and strip(text):
            job = self.jobs()[-1] if self.jobs() else None     # still drawing: the change waits for it (run.py lock)
        if job is None:
            return ""
        self.start(job, strip(text) if is_edit(text) else text.strip())
        return "changed"

    def prune(self) -> None:
        for old in self.jobs()[:-KEEP]:
            for f in old.rglob("*"):
                if f.is_file():
                    f.unlink()
            for d in sorted((p for p in old.rglob("*") if p.is_dir()), reverse=True):
                d.rmdir()
            old.rmdir()
