# -*- coding: utf-8 -*-
"""Public exporter: DB events -> data/ggongbab/latest.json and archive/index.json.

Only status=published, needs_review=false, confidence >= threshold and not
expired events are written to the live feed. The payload contains no sender
addresses, raw text/HTML, Dooray ids, prompts or private attachment links.

Since 2026-10-18 an event may also carry `sessions` (each day of a multi-day event with its own time,
and its own venue or food when the source says so) and `audience` (who it is for, "stated" or
"inferred"); see parse_extras.py.

Since 2026-10-31 (owner decision) a source may be `instagram`, with the post's own link, or `tip`
(a reader tip), when the Dooray collection task was handed over by the Instagram radar or the tip
board with its full marker (source_origin.py).

The ggongbab feed lists explicit free food, and since 2026-10-14 (owner decision) also events with
a prize draw or giveaway for participants: such an event carries `giveaway`, and the page marks
it 🎁 and keeps it out of the free-food counts. `food.source` says where the food evidence was
read: "text", or "poster" when it was only in an attached image.

The archive (past listings) holds the same rows once they have expired, for a
30-day public window, and only if they already appeared in a published file:
eligible now is not proof of having been listed (a mail-archive backfill can
store events that ended before any export saw them). An archived row means
"this was a public listing and it has ended", never that the event took place.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import content_labels

from .config import DATA_DIR, KST, Settings
from .parse_extras import public_audience, public_sessions
from .parsers.validator import parse_iso
from .public_sanitizer import public_text, public_url
from .source_origin import instagram_post_url

# The name each source type carries in the public data: the shared labels (data/content/labels.json).
PUBLIC_SOURCE_NAMES = content_labels.source_data_names()
TRI = ("true", "false", "unknown")
ARCHIVE_WINDOW_DAYS = 30
# The public files' contract version (schemas/ggongbab-*.schema.json). Readers ignore it; a
# change a reader must know about bumps it, with both versions accepted while pages catch up.
SCHEMA_VERSION = 1
# Rows are read back further than the window, so a multi-day event that started
# before it but ended inside it is not missed.
ARCHIVE_LOOKBACK_DAYS = 60
ARCHIVE_DIR = "archive"
ARCHIVE_FILE = "index.json"


def kst_iso(value: Any) -> Optional[str]:
    """Render a timestamp in Asia/Seoul (+09:00).

    Postgres returns timestamptz in UTC. The feed is campus-local, so every public
    timestamp is converted before export; the database keeps its own representation.
    """
    if value is None or value == "":
        return None
    dt = value if isinstance(value, datetime) else parse_iso(str(value))
    if dt is None:
        return None
    return dt.astimezone(KST).isoformat(timespec="seconds")


# The kind of food from its own description, when the parser left it "unknown" (owner 2026-12-10: the card
# shows 시간 / 장소 / 식사 종류). Only unambiguous words; anything else stays "unknown". A meal word wins
# over a snack word ("치킨과 쿠키" is a meal), a snack word over a drink ("커피와 케이크" is a snack).
FOOD_KIND_WORDS = (
    ("lunchbox", ("도시락", "lunch box", "lunchbox", "box lunch")),
    ("meal", ("식사", "점심", "저녁", "석식", "중식", "뷔페", "케이터링", "초밥", "스시", "버거", "햄버거", "피자", "치킨",
              "족발", "보쌈", "비빔밥", "국밥", "덮밥", "라면", "김밥", "파스타", "쌀국수", "짜장", "짬뽕", "탕수육",
              "삼겹살", "불고기", "샌드위치", "burger", "pizza", "chicken", "sushi", "lunch", "dinner", "meal", "buffet",
              "catering", "sandwich")),
    ("snack", ("간식", "다과", "과자", "쿠키", "케이크", "빵", "도넛", "마카롱", "떡", "아이스크림", "디저트", "스낵",
               "snack", "cookie", "cake", "bread", "donut", "dessert", "refreshment")),
    ("beverage", ("음료", "커피", "주스", "라떼", "coffee", "juice", "drink", "beverage")),
)


def infer_food_kind(description) -> str:
    text = str(description or "").lower()
    for kind, words in FOOD_KIND_WORDS:
        if any(word in text for word in words):
            return kind
    return "unknown"


def tri_state(value: Any) -> str:
    """Keep true/false/unknown intact. 'not stated' must never collapse into 'no'."""
    text = str(value or "unknown").strip().lower()
    return text if text in TRI else "unknown"


def _when(value: Any) -> Optional[datetime]:
    return parse_iso(value) if isinstance(value, str) else value


def publication_eligible(row: dict[str, Any], settings: Settings, *, food_only: bool = False) -> bool:
    """The publication policy apart from the clock. The live snapshot, the database
    projection and the archive share it, so none of them has a weaker reading."""
    if row.get("contentType", row.get("content_type", "free_food")) != "free_food":
        return False  # A news row requires a separately validated free event to coexist.
    if food_only and tri_state(row.get("food_provided")) != "true" and tri_state(row.get("giveaway")) != "true":
        return False
    if row.get("status") != "published" or row.get("needs_review") is not False:
        return False
    confidence = float(row.get("confidence") or 0)
    if not math.isfinite(confidence) or not settings.publish_confidence_threshold <= confidence <= 1:
        return False
    start, end = _when(row.get("event_start")), _when(row.get("event_end"))
    if not isinstance(start, datetime) or start.tzinfo is None:
        return False
    return not (row.get("event_end") and (not isinstance(end, datetime) or end.tzinfo is None or end < start))


def last_moment(row: dict[str, Any]) -> Optional[datetime]:
    """When the event is last on: its end, else its last public session's end (or start), else its start.

    A multi-day event with sessions and no event_end used to expire three hours after its first
    session (audit 2026-11-13). Only sessions that public_sessions accepts count, the same ones
    the feed shows."""
    start, end = _when(row.get("event_start")), _when(row.get("event_end"))
    if end is not None:
        return end
    sessions = public_sessions(row.get("_extras"), row.get("event_start"), row.get("event_end"))
    if sessions:
        last = parse_iso(sessions[-1].get("endAt") or sessions[-1].get("startAt"))
        if last is not None and (start is None or last > start):
            return last
    return start


def is_expired(row: dict[str, Any], now: datetime, grace_hours: int) -> bool:
    last = last_moment(row)
    if last is None:
        return True  # undated events are never published
    return last + timedelta(hours=grace_hours) < now


def public_event(row: dict[str, Any]) -> dict[str, Any]:
    sources = []
    seen: set[str] = set()
    for src in row.get("_sources") or []:
        stype = src.get("type") or "unknown"
        if stype not in PUBLIC_SOURCE_NAMES or stype in seen:
            continue
        seen.add(stype)
        entry = {"type": stype, "name": PUBLIC_SOURCE_NAMES[stype]}
        # Only public web links: a notice, Babdoduk's own entry, or the Instagram post itself (its
        # canonical permalink). Dooray/task links are never exported, and a reader tip has no link.
        url = instagram_post_url(src.get("url")) if stype == "instagram" else public_url(src.get("url"))
        if stype in {"kaist_public", "manual", "instagram"} and url:
            entry["url"] = url
        sources.append(entry)
    food_provided = tri_state(row.get("food_provided"))
    food = {
        "provided": food_provided,
        # A type without provision is meaningless (and refused by validate_content).
        "type": (public_text(row.get("food_type")) or "unknown") if food_provided == "true" else "unknown",
        "description": public_text(row.get("food_description")),
    }
    if food["type"] == "unknown" and food_provided == "true":
        food["type"] = infer_food_kind(food["description"])
    if food_provided == "true" and row.get("food_evidence_source") in ("text", "poster"):
        food["source"] = row["food_evidence_source"]
    event = {
        "id": row["id"],
        "title": public_text(row.get("title")),
        "summary": public_text(row.get("summary")),
        "startAt": kst_iso(row.get("event_start")),
        "endAt": kst_iso(row.get("event_end")),
        "dateText": public_text(row.get("date_text")),
        "timeText": public_text(row.get("time_text")),
        "location": {
            "name": public_text(row.get("location_name")),
            "building": public_text(row.get("building")),
            "room": public_text(row.get("room")),
        },
        "food": food,
        "organizer": public_text(row.get("organizer")),
        "eligibility": public_text(row.get("eligibility")),
        "registration": {
            "required": tri_state(row.get("registration_required")),
            "deadline": kst_iso(row.get("registration_deadline")),
            "url": public_url(row.get("registration_url")),
        },
        "confidence": round(float(row.get("confidence") or 0), 3),
        "sources": sources,
    }
    if tri_state(row.get("giveaway")) == "true":
        event["giveaway"] = {"provided": "true", "description": public_text(row.get("giveaway_description"))}
    # 2026-10-18: every day of a multi-day event and who it is for. Both come from the stored AI parse
    # (parse_extras), are optional, and are dropped whole when they do not fit the event.
    extras = row.get("_extras")
    sessions = public_sessions(extras, row.get("event_start"), row.get("event_end"))
    if sessions:
        event["sessions"] = sessions
    audience = public_audience(extras)
    if audience:
        event["audience"] = audience
    return event


def select_public_events(rows: list[dict[str, Any]], settings: Settings, now: datetime,
                         *, food_only: bool = False) -> list[dict[str, Any]]:
    """The single selection policy for snapshot and database projection."""
    horizon = now + timedelta(days=settings.export_horizon_days)
    events = []
    for row in rows:
        # Keep the generic tri-state serializer reusable; the ggongbab feed
        # opts into its explicit-food publication policy at the export boundary.
        if not publication_eligible(row, settings, food_only=food_only):
            continue
        start = _when(row.get("event_start"))
        if is_expired(row, now, settings.expired_grace_hours):
            continue
        if start and start > horizon:
            continue
        events.append(public_event(row))
    events.sort(key=lambda e: (e["startAt"] or "9999", e["title"]))
    return events


def build_payload(rows: list[dict[str, Any]], settings: Settings, now: Optional[datetime] = None,
                  *, food_only: bool = False) -> dict[str, Any]:
    now = now or datetime.now(KST)
    events = select_public_events(rows, settings, now, food_only=food_only)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": now.astimezone(KST).isoformat(timespec="seconds"),
        "timezone": "Asia/Seoul",
        "count": len(events),
        "events": events,
    }


_EVENT_TAG = re.compile(r"events\[(\d+)\]")


def drop_invalid_events(payload: dict[str, Any], now: datetime) -> tuple[dict[str, Any], int]:
    """The payload without the events that fail the public validator, and how many were dropped.

    One bad event used to fail the whole export, so every other listing went stale with it
    (audit 2026-11-13). Each event is validated on its own first; the cross-event rules
    (duplicate id, same-day look-alike title) then drop the later event they name. A file-level
    error cannot be fixed by dropping events and is left for the caller's full validation.
    """
    from validate_content import validate_ggongbab_payload  # scripts/ is on the path of every caller

    def check(events: list[dict[str, Any]]) -> list[str]:
        return validate_ggongbab_payload({**payload, "count": len(events), "events": events}, now)

    events = payload.get("events") or []
    kept = [event for event in events if not check([event])]
    for _ in range(len(kept)):
        bad = {int(m.group(1)) for error in check(kept) for m in [_EVENT_TAG.match(error)] if m}
        if not bad:
            break
        kept = [event for index, event in enumerate(kept) if index not in bad]
    return {**payload, "count": len(kept), "events": kept}, len(events) - len(kept)


def write_payload(payload: dict[str, Any], out_dir: Path = DATA_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "latest.json"
    tmp = out_dir / "latest.json.tmp"
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


# ---------------------------------------------------------------------------
# Past listings (data/ggongbab/archive/index.json)
# ---------------------------------------------------------------------------
def archived_event(row: dict[str, Any]) -> dict[str, Any]:
    """A past listing: the public fields without registration or confidence.

    Nothing in an archived record can be signed up for, so the page has no
    registration link or deadline to render.
    """
    event = public_event(row)
    event.pop("registration", None)
    event.pop("confidence", None)
    return event


def archive_sort(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Most recently ended first; ties by id, so the order never depends on the input."""
    return sorted(sorted(events, key=lambda e: e["id"]),
                  key=lambda e: e.get("endAt") or e.get("startAt") or "", reverse=True)


def build_archive(rows: list[dict[str, Any]], settings: Settings,
                  now: Optional[datetime] = None, *, window_days: int = ARCHIVE_WINDOW_DAYS) -> dict[str, Any]:
    """Past free food: eligible rows that the live feed drops as expired.

    Uses the live feed's own eligibility and is_expired at the same `now`, so a
    row is never both live and archived, and never current in one and ended in
    the other. A row collected only after it ended (the collectors were down)
    is archived too (owner 2026-11-18, after the Dooray outage of 11-13..18:
    "지난거는 지난 꽁밥에 넣어야지"); the 30-day window still bounds the file.
    """
    now = now or datetime.now(KST)
    cutoff = now - timedelta(days=window_days)
    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in rows:
        event_id = row.get("id")
        if not isinstance(event_id, str) or event_id in seen:
            continue
        if not publication_eligible(row, settings, food_only=True):
            continue
        last = last_moment(row)
        if last is None or last < cutoff:
            continue  # undated rows are never published; older ones leave the public window
        if not is_expired(row, now, settings.expired_grace_hours):
            continue  # still in latest.json
        seen.add(event_id)
        events.append(archived_event(row))
    events = archive_sort(events)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": now.astimezone(KST).isoformat(timespec="seconds"),
        "timezone": "Asia/Seoul",
        "windowDays": window_days,
        "count": len(events),
        "events": events,
    }


def write_archive(payload: dict[str, Any], out_dir: Path = DATA_DIR) -> Path:
    folder = out_dir / ARCHIVE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ARCHIVE_FILE
    tmp = folder / (ARCHIVE_FILE + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path
