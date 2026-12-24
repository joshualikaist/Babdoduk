# -*- coding: utf-8 -*-
"""The review panel's results for the ops agent, and the owner's choices on them (docs/OPS_AGENT.md).

Owner 2026-12-24 ("ㅇㅇ 그렇게 진행해줘"): the agent answered "nothing to decide" while the panel had left two
findings for the owner. It now reads the newest review (data/panel/latest.json on origin/lab) and the
automatic fixer's report (.local/panel-auto/autofix-claude.json, written by scripts/panel/autofix.sh), and
asks each finding the fixer left for the owner once, with buttons.

A tap only records the choice in .local/ops-agent/panel.json. Nothing here edits the site, starts a review
or spends a model call: the next Claude session carries the choices out and marks them done.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .ops_storage import atomic_json, read_json

STORE = "panel.json"                                   # .local/ops-agent/panel.json
REVIEW = "data/panel/latest.json"
REPORT = "panel-auto/autofix-claude.json"              # .local/
REF = "origin/lab"
KEEP = 60
CAPTION = 950                                          # a Telegram photo caption holds 1024 characters
CHOICES = {"ok": "제안대로 하기", "no": "지금 그대로 두기", "see": "시안 먼저 보기"}
SHOT = re.compile(r"data/panel/shots/[A-Za-z0-9_-]{1,80}\.webp")
FINDING = re.compile(r"[A-Za-z0-9_-]{1,20}")


def item_id(run_at: str, finding: str) -> str:
    """Stable per review and finding, in the form of an ops agent question (telegram_review.ASK_ID)."""
    return hashlib.sha256(f"{run_at}|{finding}".encode()).hexdigest()[:12]


class Panel:
    def __init__(self, root: Path, *, run: Callable, now: Callable):
        self.root, self.run, self.now = Path(root), run, now
        self.local = self.root / ".local"
        self.path = self.local / "ops-agent" / STORE

    # --- sources ----------------------------------------------------------------------------------
    def _git(self, *args: str, text: bool = True):
        try:
            done = self.run(["git", "-C", str(self.root), *args], capture_output=True, text=text, timeout=60,
                            cwd=str(self.root))
        except Exception:  # noqa: BLE001 - no network or no git: the review is simply not readable now
            return None
        return done.stdout if done.returncode == 0 else None

    def fetch(self) -> None:
        self._git("fetch", "-q", "origin")

    def review(self) -> dict:
        try:
            data = json.loads(self._git("show", f"{REF}:{REVIEW}") or "")
        except ValueError:
            return {}
        return data if isinstance(data, dict) and isinstance(data.get("threads"), list) \
            and isinstance(data.get("run"), dict) and data["run"].get("at") else {}

    def report(self, review: dict) -> dict:
        """{"fixed": {id: what}, "skipped": {id: why}} of the fixer's run after this review; {} without one."""
        path = self.local / REPORT
        try:
            if path.stat().st_mtime < datetime.strptime(review["run"]["at"], "%Y-%m-%dT%H:%M:%S%z").timestamp():
                return {}                              # an earlier review's report
            text = json.loads(path.read_text(encoding="utf-8")).get("result") or ""
            data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
            return {"fixed": {str(r["id"]): str(r.get("what") or "") for r in data.get("fixed") or []},
                    "skipped": {str(r["id"]): str(r.get("why") or "") for r in data.get("skipped") or []}}
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            return {}

    def shot(self, name: str) -> Optional[tuple[str, bytes]]:
        if not SHOT.fullmatch(name or ""):
            return None
        data = self._git("show", f"{REF}:{name}", text=False)
        try:
            from PIL import Image
            out = io.BytesIO()
            Image.open(io.BytesIO(data)).convert("RGB").save(out, "JPEG", quality=85)
        except Exception:  # noqa: BLE001 - the question works without its picture
            return None
        return "image/jpeg", out.getvalue()

    # --- the owner's choices ----------------------------------------------------------------------
    def items(self) -> dict:
        data = read_json(self.path, {})
        items = data.get("items") if isinstance(data, dict) else None
        return items if isinstance(items, dict) else {}

    def save(self, items: dict) -> None:
        keep = sorted(items.items(), key=lambda kv: float(kv[1].get("asked_at") or 0))[-KEEP:]
        atomic_json(self.path, {"items": dict(keep)})

    def collect(self) -> list[str]:
        """Adds the newest review's findings that wait for the owner; the ids that are new."""
        review = self.review()
        if not review:
            return []
        skipped, items, new = self.report(review).get("skipped") or {}, self.items(), []
        for thread in review["threads"]:
            finding = str(thread.get("id") or "")
            if finding not in skipped or not FINDING.fullmatch(finding):
                continue
            key = item_id(review["run"]["at"], finding)
            if key in items:
                continue
            items[key] = {"run": review["run"]["at"], "finding": finding, "asked_at": round(self.now(), 3),
                          **{k: str(thread.get(k) or "")[:600] for k in ("title", "page", "fix", "decision", "shot")},
                          "why": skipped[finding][:300], "choice": None, "chosen_at": None, "done": False}
            new.append(key)
        if new:
            self.save(items)
        return new

    def open(self) -> list[str]:
        return [k for k, v in self.items().items() if not v.get("choice") and not v.get("done")]

    def choose(self, key: str, action: str) -> Optional[dict]:
        """Records a tap. The owner may change their mind until the choice was carried out."""
        items = self.items()
        item = items.get(key)
        if item is None or action not in CHOICES:
            return None
        if not item.get("done"):
            item["choice"], item["chosen_at"] = action, round(self.now(), 3)
            self.save(items)
        return item

    def finish(self, key: str) -> bool:
        """A Claude session carried the choice out."""
        items = self.items()
        if key not in items:
            return False
        items[key]["done"] = True
        self.save(items)
        return True

    # --- texts ------------------------------------------------------------------------------------
    @staticmethod
    def question(item: dict) -> str:
        head = f"🧐 평가단 지적: 주인님이 골라 주세요\n\n{item['title'][:150]}"
        body = f"\n\n제안: {item['fix'][:280]}\n\n주인님께 여쭙는 까닭: {(item['why'] or item['decision'])[:250]}"
        return (head + body)[:CAPTION]

    def summary(self) -> str:
        """What the model reads: the newest review and where each finding stands."""
        review, items = self.review(), self.items()
        rows = []
        if review:
            report = self.report(review)
            rows.append(f"newest review: {review['run']['at']}; 총평: {str(review.get('overall') or '')[:500]}")
            for t in review["threads"]:
                finding = str(t.get("id") or "")
                item = items.get(item_id(review["run"]["at"], finding))
                if item:
                    where = self._where(item)
                elif finding in (report.get("fixed") or {}):
                    where = "fixed automatically: " + report["fixed"][finding][:200]
                else:
                    where = {"accept": "accepted, not fixed yet (developer work)",
                             "reject": "rejected by the panel, nothing to do"}.get(t.get("verdict"), "left open by the panel")
                rows.append(f"- {str(t.get('title') or '')[:150]} | 제안: {str(t.get('fix') or '')[:200]} | {where}")
        current = (review.get("run") or {}).get("at")
        older = [v for v in items.values() if v["run"] != current and not v.get("done")
                 and v.get("choice") != "no"]
        rows += [f"- (earlier review {v['run'][:10]}) {v['title'][:150]} | {self._where(v)}" for v in older[-10:]]
        rows.append(f"findings waiting for the owner's choice: {len(self.open())}")
        return "\n".join(rows)

    @staticmethod
    def _where(item: dict) -> str:
        if not item.get("choice"):
            return "closed" if item.get("done") else "WAITING FOR THE OWNER'S CHOICE"
        if item["choice"] == "no":
            return f"the owner chose: {CHOICES['no']}; nothing to do"
        return f"the owner chose: {CHOICES[item['choice']]}; " + ("carried out" if item.get("done") else "Claude has not done it yet")
