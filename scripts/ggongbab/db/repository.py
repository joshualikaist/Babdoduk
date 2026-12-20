# -*- coding: utf-8 -*-
"""Repository layer: one interface, two implementations.

* SupabaseRepository - production, PostgREST over the private schema.
* MemoryRepository   - tests and --dry-run; same semantics without a database.
"""
from __future__ import annotations

import re
import uuid
from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any, Optional, Protocol

import content_labels

from ..config import KST, PROMPT_VERSION
from ..parse_extras import RUN_BATCH, attach_extras
from ..models import RawAttachment, RawItem
from ..source_origin import public_type
from .supabase_client import SupabaseClient, SupabaseError

CACHE_BATCH_SIZE = 25  # Bound URL length for UUID and SHA-256 filters.
SOURCE_NAMES = content_labels.source_data_names()   # data/content/labels.json
SOURCE_PRIORITY = {"manual": 5, "dooray": 10, "dooray_mailbox": 15, "kaist_public": 20, "portal": 30}


def _now() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


# A post id goes into a PostgREST in.(...) list; anything unusual is never looked up.
_SAFE_EXTERNAL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _row_settled(row: dict[str, Any]) -> bool:
    """The stored row already has its final outcome for the current prompt version."""
    runs = row.get("ai_parse_runs")
    if not runs or runs[0].get("content_hash") != row.get("content_hash"):
        return False
    event = runs[0].get("is_event")
    return event is False or (event is True and bool(row.get("event_sources")))


class Repository(Protocol):
    def source_id(self, source_type: str) -> str: ...
    def find_raw_item(self, source_type: str, external_id: str) -> Optional[dict[str, Any]]: ...
    def upsert_raw_item(self, item: RawItem) -> dict[str, Any]: ...
    def touch_raw_item(self, raw_item_id: str) -> None: ...
    def settled_posts(self, source_type: str, external_ids: list[str]) -> dict[str, Optional[str]]: ...
    def touch_cached_batch(self, items: list[RawItem]) -> bool: ...
    def upsert_attachments(self, raw_item_id: str, attachments: list[RawAttachment]) -> None: ...
    def cached_parse(self, raw_item_id: str, content_hash: str, prompt_version: str = ...) -> Optional[dict[str, Any]]: ...
    def insert_ai_run(self, row: dict[str, Any]) -> None: ...
    def events_linked_to(self, raw_item_id: str) -> list[str]: ...
    def event_source_count(self, event_id: str) -> int: ...
    def candidate_events(self, around: Optional[datetime]) -> list[dict[str, Any]]: ...
    def insert_event(self, row: dict[str, Any]) -> str: ...
    def update_event(self, event_id: str, row: dict[str, Any]) -> None: ...
    def link_event_source(self, event_id: str, raw_item_id: str, score: float) -> None: ...
    def get_event(self, event_id: str) -> Optional[dict[str, Any]]: ...
    def record_conflict(self, event_id: str, raw_item_id: str, reasons: list[str]) -> None: ...
    def publishable_events(self) -> list[dict[str, Any]]: ...
    def recent_published_events(self, days: int) -> list[dict[str, Any]]: ...
    def public_feed_generation(self) -> int: ...
    def public_feed_has_links(self) -> bool: ...
    def replace_public_feed(self, generation: int, rows: list[dict[str, Any]]) -> int: ...
    def review_events(self) -> list[dict[str, Any]]: ...
    def start_ingest_run(self, source_type: str) -> str: ...
    def finish_ingest_run(self, run_id: str, **fields: Any) -> None: ...


# ---------------------------------------------------------------------------
class SupabaseRepository:
    def __init__(self, client: SupabaseClient):
        self.client = client
        self._sources: dict[str, str] = {}

    def source_id(self, source_type: str) -> str:
        if source_type not in self._sources:
            rows = self.client.select("sources", {"type": f"eq.{source_type}", "select": "id,type", "limit": 1})
            if not rows:
                rows = self.client.insert("sources", {"type": source_type, "name": SOURCE_NAMES.get(source_type, source_type),
                                                      "priority": SOURCE_PRIORITY.get(source_type, 100)})
            self._sources[source_type] = rows[0]["id"]
        return self._sources[source_type]

    def find_raw_item(self, source_type: str, external_id: str) -> Optional[dict[str, Any]]:
        rows = self.client.select("raw_items", {
            "source_id": f"eq.{self.source_id(source_type)}",
            "external_id": f"eq.{external_id}",
            "select": "id,content_hash,source_updated_at,metadata",
            "limit": 1,
        })
        return rows[0] if rows else None

    def upsert_raw_item(self, item: RawItem) -> dict[str, Any]:
        row = {
            "source_id": self.source_id(item.source_type),
            "external_id": item.external_id,
            "subject": item.subject,
            "sender_name": item.sender_name,
            "sender_email": item.sender_email,
            "raw_text": item.raw_text,
            "raw_html": item.raw_html,
            "source_url": item.source_url,
            "source_created_at": item.source_created_at.isoformat() if item.source_created_at else None,
            "source_updated_at": item.source_updated_at.isoformat() if item.source_updated_at else None,
            "content_hash": item.content_hash,
            "metadata": item.metadata,
            "last_seen_at": _now(),
        }
        rows = self.client.upsert("raw_items", row, on_conflict="source_id,external_id", select="id")
        return rows[0]

    def touch_raw_item(self, raw_item_id: str) -> None:
        self.client.update("raw_items", {"id": raw_item_id}, {"last_seen_at": _now()}, returning=False)

    def touch_cached_batch(self, items: list[RawItem]) -> bool:
        """Fast path for an entire unchanged batch. Any uncertainty uses the normal item path."""
        if len(items) < 2 or len(items) > CACHE_BATCH_SIZE:
            return False
        source = items[0].source_type
        # Portal has an additional ordering check for replayed revisions.
        if source == "portal" or any(item.source_type != source for item in items):
            return False
        by_hash = {item.content_hash: item for item in items}
        if len(by_hash) != len(items) or len({item.external_id for item in items}) != len(items):
            return False
        source_id = self.source_id(source)
        params = {
            "source_id": f"eq.{source_id}", "content_hash": f"in.({','.join(by_hash)})",
            "select": ("id,external_id,content_hash,origin:metadata->>origin,"
                       "ai_parse_runs(content_hash,is_event:parsed_json->is_event),event_sources(event_id)"),
            "ai_parse_runs.prompt_version": f"eq.{PROMPT_VERSION}",
            "ai_parse_runs.role": "eq.primary", "ai_parse_runs.status": "eq.ok",
            "ai_parse_runs.order": "created_at.desc", "ai_parse_runs.limit": 1,
            "event_sources.limit": 1, "limit": len(items),
        }
        try:
            rows = self.client.select("raw_items", params)
        except SupabaseError:
            # Older PostgREST schema caches may not yet see the embedded relationships.
            return False
        if len(rows) != len(items) or {row.get("content_hash") for row in rows} != by_hash.keys():
            return False
        for row in rows:
            item = by_hash[row["content_hash"]]
            if row.get("external_id") != item.external_id or row.get("origin") != item.metadata.get("origin"):
                return False
            runs = row.get("ai_parse_runs")
            if not runs or runs[0].get("content_hash") != row["content_hash"]:
                return False
            event = runs[0].get("is_event")
            if event is not False and not (event is True and row.get("event_sources")):
                return False
        return self.client.touch_cached_rows(source_id, [row["id"] for row in rows],
                                             [row["content_hash"] for row in rows], _now())

    def settled_posts(self, source_type: str, external_ids: list[str]) -> dict[str, Optional[str]]:
        """Which of these posts need no new download: external id -> the updatedAt stored with it.

        A post qualifies when it is stored, its stored text was parsed under the current prompt
        and its outcome is accounted for (not an event, or linked to an event): the same test as
        touch_cached_batch, so a run that downloaded it would only have skipped it again. The
        rows found are acknowledged (last_seen_at) like a cached batch. Any doubt, such as an
        unusual id, a schema cache that cannot embed, or rows that moved between the read and
        the write, leaves the post out and the caller downloads it as before.
        """
        ids = [i for i in dict.fromkeys(external_ids) if _SAFE_EXTERNAL_ID.match(i)]
        source_id = self.source_id(source_type)
        settled: dict[str, Optional[str]] = {}
        for start in range(0, len(ids), CACHE_BATCH_SIZE):
            chunk = ids[start:start + CACHE_BATCH_SIZE]
            params = {
                "source_id": f"eq.{source_id}", "external_id": f"in.({','.join(chunk)})",
                "select": ("id,external_id,content_hash,stored_updated:metadata->>dooray_updated_at,"
                           "ai_parse_runs(content_hash,is_event:parsed_json->is_event),event_sources(event_id)"),
                "ai_parse_runs.prompt_version": f"eq.{PROMPT_VERSION}",
                "ai_parse_runs.role": "eq.primary", "ai_parse_runs.status": "eq.ok",
                "ai_parse_runs.order": "created_at.desc", "ai_parse_runs.limit": 1,
                "event_sources.limit": 1, "limit": len(chunk),
            }
            try:
                rows = self.client.select("raw_items", params)
            except SupabaseError:
                continue
            good = [row for row in rows if _row_settled(row)]
            if not good:
                continue
            try:
                touched = self.client.touch_cached_rows(source_id, [row["id"] for row in good],
                                                        [row["content_hash"] for row in good], _now())
            except SupabaseError:
                continue
            if touched:
                for row in good:
                    settled[row["external_id"]] = row.get("stored_updated")
        return settled

    def upsert_attachments(self, raw_item_id: str, attachments: list[RawAttachment]) -> None:
        if not attachments:
            return
        rows = [{
            "raw_item_id": raw_item_id,
            "external_file_id": a.external_file_id,
            "filename": a.filename or None,
            "mime_type": a.mime_type or None,
            "size": a.size or None,
            "sha256": a.sha256 or None,
            "parse_status": a.parse_status,
            "metadata": {"inline": a.inline},
        } for a in attachments]
        self.client.upsert("attachments", rows, on_conflict="raw_item_id,external_file_id")

    def cached_parse(self, raw_item_id: str, content_hash: str,
                     prompt_version: str = PROMPT_VERSION) -> Optional[dict[str, Any]]:
        rows = self.client.select("ai_parse_runs", {
            "raw_item_id": f"eq.{raw_item_id}",
            "content_hash": f"eq.{content_hash}",
            "prompt_version": f"eq.{prompt_version}",
            "status": "eq.ok",
            "role": "eq.primary",
            "select": "parsed_json,model,confidence,input_kind,created_at",
            "order": "created_at.desc",
            "limit": 1,
        })
        return rows[0] if rows and rows[0].get("parsed_json") else None

    def event_source_count(self, event_id: str) -> int:
        return len(self.client.select("event_sources", {"event_id": f"eq.{event_id}", "select": "raw_item_id"}))

    def insert_ai_run(self, row: dict[str, Any]) -> None:
        self.client.insert("ai_parse_runs", row, returning=False)

    def events_linked_to(self, raw_item_id: str) -> list[str]:
        rows = self.client.select("event_sources", {"raw_item_id": f"eq.{raw_item_id}", "select": "event_id"})
        return [r["event_id"] for r in rows]

    def candidate_events(self, around: Optional[datetime]) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"status": "neq.rejected", "order": "event_start.asc", "limit": 500}
        if around:
            lo = (around - timedelta(days=3)).isoformat()
            hi = (around + timedelta(days=3)).isoformat()
            params["event_start"] = f"gte.{lo}"
            params["and"] = f"(event_start.lte.{hi})"
        else:
            params["event_start"] = "is.null"
        return self.client.select("events", params)

    def insert_event(self, row: dict[str, Any]) -> str:
        now = _now()
        rows = self.client.insert("events", {**row, "first_seen_at": now, "last_seen_at": now})
        return rows[0]["id"]

    def update_event(self, event_id: str, row: dict[str, Any]) -> None:
        payload = {k: v for k, v in row.items() if k not in {"id", "created_at", "updated_at", "first_seen_at"}}
        payload["last_seen_at"] = _now()
        self.client.update("events", {"id": event_id}, payload)

    def link_event_source(self, event_id: str, raw_item_id: str, score: float) -> None:
        self.client.upsert("event_sources", {"event_id": event_id, "raw_item_id": raw_item_id, "match_score": score},
                           on_conflict="event_id,raw_item_id", ignore_duplicates=True)

    def get_event(self, event_id: str) -> Optional[dict[str, Any]]:
        rows = self.client.select("events", {"id": f"eq.{event_id}", "limit": 1})
        return rows[0] if rows else None

    def record_conflict(self, event_id: str, raw_item_id: str, reasons: list[str]) -> None:
        summary = "; ".join(reason for reason in reasons if reason)[:500]
        if not summary:
            return
        self.client.insert("event_conflicts", {
            "event_id": event_id,
            "raw_item_id": raw_item_id,
            "summary": summary,
        })

    def _with_sources(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not events:
            return events
        ids = ",".join(e["id"] for e in events)
        links = self.client.select_all("event_sources", {"event_id": f"in.({ids})", "select": "event_id,raw_item_id",
                                                        "order": "event_id.asc,raw_item_id.asc"})
        raw_ids = ",".join(sorted({l["raw_item_id"] for l in links})) if links else ""
        raw_rows = self.client.select_all("raw_items", {"id": f"in.({raw_ids})", "select": "id,source_id,source_url,metadata",
                                                       "order": "id.asc"}) if raw_ids else []
        sources = {s["id"]: s for s in self.client.select_all("sources", {"select": "id,type,name", "order": "id.asc"})}
        raw_map = {r["id"]: r for r in raw_rows}
        by_event: dict[str, list[dict[str, Any]]] = {}
        for link in links:
            raw = raw_map.get(link["raw_item_id"]) or {}
            src = sources.get(raw.get("source_id"), {})
            stype, url = public_type(src.get("type", "unknown"), raw.get("metadata"), raw.get("source_url") or "")
            by_event.setdefault(link["event_id"], []).append({
                "type": stype,
                "name": SOURCE_NAMES.get(stype, src.get("name", "")) if stype != src.get("type") else src.get("name", ""),
                "url": url,
            })
        for event in events:
            event["_sources"] = by_event.get(event["id"], [])
        raw_by_event: dict[str, list[str]] = {}
        for link in links:
            raw_by_event.setdefault(link["event_id"], []).append(link["raw_item_id"])
        self._attach_extras(events, raw_by_event)
        return events

    def _attach_extras(self, events: list[dict[str, Any]], raw_ids_by_event: dict[str, list[str]]) -> None:
        """Sessions and audience come from the stored parses (ai_parse_runs.parsed_json: `events` has no
        column for them). Any failure leaves the events as they were: they simply have no extras."""
        try:
            raw_ids = sorted({raw for ids in raw_ids_by_event.values() for raw in ids})
            runs: list[dict[str, Any]] = []
            for i in range(0, len(raw_ids), RUN_BATCH):
                page = self.client.select_all("ai_parse_runs", {
                    "raw_item_id": f"in.({','.join(raw_ids[i:i + RUN_BATCH])})",
                    "prompt_version": f"eq.{PROMPT_VERSION}", "status": "eq.ok", "role": "eq.primary",
                    "select": ("raw_item_id,created_at,event_start:parsed_json->event_start,"
                               "sessions:parsed_json->sessions,audience:parsed_json->audience"),
                    "order": "id.asc"})
                for row in page:
                    runs.append({"raw_item_id": row["raw_item_id"], "created_at": row["created_at"],
                                 "parsed_json": {key: row[key] for key in ("event_start", "sessions", "audience")}})
            attach_extras(events, raw_ids_by_event, runs)
        except Exception:  # noqa: BLE001 - optional detail must never stop an export
            return

    def publishable_events(self) -> list[dict[str, Any]]:
        rows = self.client.select_all("events", {
            "status": "eq.published", "needs_review": "eq.false",
            "order": "id.asc",
        })
        # Bound relationship URL sizes; selection (including long-running events)
        # belongs to exporter policy, not a separate fixed two-day/500-row cutoff.
        return [row for i in range(0, len(rows), 100) for row in self._with_sources(rows[i:i + 100])]

    def public_feed_generation(self) -> int:
        rows = self.client.select_all("ggongbab_public_feed_state", {"select": "generation", "order": "singleton.asc"})
        if len(rows) != 1 or type(rows[0].get("generation")) is not int or rows[0]["generation"] < 0:
            from .supabase_client import SupabaseError
            raise SupabaseError("PUBLIC_FEED_GENERATION_INVALID")
        return rows[0]["generation"]

    def public_feed_has_links(self) -> bool:
        """Whether migration 007 is applied (the projection has `source_links`): a missing column is
        PostgREST's 42703; any other failure is raised."""
        from .supabase_client import SupabaseError
        try:
            self.client.select("ggongbab_public_events", {"select": "source_links", "limit": 0})
        except SupabaseError as exc:
            if "42703" in str(exc):
                return False
            raise
        return True

    def replace_public_feed(self, generation: int, rows: list[dict[str, Any]]) -> int:
        return self.client.rpc("ggongbab_replace_public_feed", {"p_generation": generation, "p_rows": rows},
                               returning=True)

    def recent_published_events(self, days: int) -> list[dict[str, Any]]:
        """Published rows that started in the last `days` days (read-only; for the past-listings archive)."""
        now = datetime.now(KST)
        # Lab reads publication rows in full pages with a unique order (select_all) and
        # bounds relationship URL sizes, as publishable_events does; build_archive sorts.
        rows = self.client.select_all("events", {
            "status": "eq.published", "needs_review": "eq.false",
            "event_start": f"gte.{(now - timedelta(days=days)).isoformat()}",
            "and": f"(event_start.lte.{now.isoformat()})",
            "order": "id.asc",
        })
        return [row for i in range(0, len(rows), 100) for row in self._with_sources(rows[i:i + 100])]

    def review_events(self) -> list[dict[str, Any]]:
        rows = self.client.select("events", {"needs_review": "eq.true", "order": "event_start.asc.nullslast", "limit": 200})
        return self._with_sources(rows)

    def start_ingest_run(self, source_type: str) -> str:
        rows = self.client.insert("ingest_runs", {"source_type": source_type, "status": "running"})
        return rows[0]["id"]

    def finish_ingest_run(self, run_id: str, **fields: Any) -> None:
        self.client.update("ingest_runs", {"id": run_id}, {"finished_at": _now(), **fields})


# ---------------------------------------------------------------------------
class MemoryRepository:
    """In-memory stand-in with the same semantics (unique keys, upserts)."""

    def __init__(self) -> None:
        self.sources: dict[str, str] = {}
        self.raw_items: dict[str, dict[str, Any]] = {}
        self.attachments: dict[tuple[str, str], dict[str, Any]] = {}
        self.ai_runs: list[dict[str, Any]] = []
        self.events: dict[str, dict[str, Any]] = {}
        self.event_sources: dict[tuple[str, str], float] = {}
        self.conflicts: list[dict[str, Any]] = []
        self.ingest_runs: dict[str, dict[str, Any]] = {}
        self.public_events: dict[str, dict[str, Any]] = {}
        self._public_generation = 0
        self.public_feed_links = True       # False: a projection that migration 007 has not reached

    def public_feed_generation(self) -> int:
        return self._public_generation

    def public_feed_has_links(self) -> bool:
        return self.public_feed_links

    def replace_public_feed(self, generation: int, rows: list[dict[str, Any]]) -> int:
        if generation != self._public_generation:
            raise ValueError("PUBLIC_FEED_CONCURRENT_SYNC")
        desired = {}
        for row in rows:
            previous = self.public_events.get(row["id"])
            if previous and previous["content_revision"] == row["content_revision"]:
                desired[row["id"]] = deepcopy(previous)
            else:
                desired[row["id"]] = {**deepcopy(row), "updated_at": _now()}
        self.public_events = desired
        self._public_generation += 1
        return self._public_generation

    def source_id(self, source_type: str) -> str:
        return self.sources.setdefault(source_type, str(uuid.uuid4()))

    def find_raw_item(self, source_type: str, external_id: str) -> Optional[dict[str, Any]]:
        sid = self.source_id(source_type)
        for row in self.raw_items.values():
            if row["source_id"] == sid and row["external_id"] == external_id:
                return dict(row)
        return None

    def upsert_raw_item(self, item: RawItem) -> dict[str, Any]:
        existing = self.find_raw_item(item.source_type, item.external_id)
        row = {
            "id": existing["id"] if existing else str(uuid.uuid4()),
            "source_id": self.source_id(item.source_type),
            "external_id": item.external_id,
            "subject": item.subject, "sender_name": item.sender_name, "sender_email": item.sender_email,
            "raw_text": item.raw_text, "raw_html": item.raw_html, "source_url": item.source_url,
            "source_created_at": item.source_created_at.isoformat() if item.source_created_at else None,
            "source_updated_at": item.source_updated_at.isoformat() if item.source_updated_at else None,
            "content_hash": item.content_hash, "metadata": item.metadata, "last_seen_at": _now(),
        }
        self.raw_items[row["id"]] = row
        return dict(row)

    def touch_cached_batch(self, items: list[RawItem]) -> bool:
        return False  # No network round trips in the memory implementation.

    def settled_posts(self, source_type: str, external_ids: list[str]) -> dict[str, Optional[str]]:
        settled: dict[str, Optional[str]] = {}
        for external_id in dict.fromkeys(external_ids):
            row = self.find_raw_item(source_type, external_id)
            if not row:
                continue
            cached = self.cached_parse(row["id"], row["content_hash"])
            if cached is None:
                continue
            is_event = (cached.get("parsed_json") or {}).get("is_event", True)
            if is_event and not self.events_linked_to(row["id"]):
                continue
            self.touch_raw_item(row["id"])
            settled[external_id] = (row.get("metadata") or {}).get("dooray_updated_at")
        return settled

    def touch_raw_item(self, raw_item_id: str) -> None:
        if raw_item_id in self.raw_items:
            self.raw_items[raw_item_id]["last_seen_at"] = _now()

    def upsert_attachments(self, raw_item_id: str, attachments: list[RawAttachment]) -> None:
        for a in attachments:
            self.attachments[(raw_item_id, a.external_file_id)] = {
                "raw_item_id": raw_item_id, "external_file_id": a.external_file_id, "filename": a.filename,
                "mime_type": a.mime_type, "size": a.size, "sha256": a.sha256, "parse_status": a.parse_status,
            }

    def cached_parse(self, raw_item_id: str, content_hash: str,
                     prompt_version: str = PROMPT_VERSION) -> Optional[dict[str, Any]]:
        for run in reversed(self.ai_runs):
            if run["raw_item_id"] == raw_item_id and run.get("content_hash") == content_hash \
                    and run.get("prompt_version") == prompt_version \
                    and run["status"] == "ok" and run.get("role", "primary") == "primary" and run.get("parsed_json"):
                return run
        return None

    def event_source_count(self, event_id: str) -> int:
        return sum(1 for (e, _r) in self.event_sources if e == event_id)

    def insert_ai_run(self, row: dict[str, Any]) -> None:
        self.ai_runs.append({"created_at": _now(), **row})

    def events_linked_to(self, raw_item_id: str) -> list[str]:
        return [e for (e, r) in self.event_sources if r == raw_item_id]

    def candidate_events(self, around: Optional[datetime]) -> list[dict[str, Any]]:
        out = []
        for row in self.events.values():
            if row.get("status") == "rejected":
                continue
            start = row.get("event_start")
            if around is None:
                if start is None:
                    out.append(dict(row))
                continue
            if start is None:
                continue
            dt = datetime.fromisoformat(start)
            if abs((dt - around).total_seconds()) <= 3 * 86400:
                out.append(dict(row))
        return out

    def insert_event(self, row: dict[str, Any]) -> str:
        event_id = str(uuid.uuid4())
        now = _now()
        self.events[event_id] = {"id": event_id, "first_seen_at": now, "last_seen_at": now, "created_at": now, **row}
        return event_id

    def update_event(self, event_id: str, row: dict[str, Any]) -> None:
        current = self.events[event_id]
        current.update({k: v for k, v in row.items() if k not in {"id", "created_at", "first_seen_at"}})
        current["last_seen_at"] = _now()
        current["updated_at"] = _now()

    def link_event_source(self, event_id: str, raw_item_id: str, score: float) -> None:
        self.event_sources.setdefault((event_id, raw_item_id), score)

    def get_event(self, event_id: str) -> Optional[dict[str, Any]]:
        row = self.events.get(event_id)
        return dict(row) if row else None

    def record_conflict(self, event_id: str, raw_item_id: str, reasons: list[str]) -> None:
        summary = "; ".join(reason for reason in reasons if reason)[:500]
        if summary:
            self.conflicts.append({
                "event_id": event_id,
                "raw_item_id": raw_item_id,
                "summary": summary,
            })

    def _with_sources(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        type_by_source = {v: k for k, v in self.sources.items()}
        for event in events:
            srcs = []
            for (e, r), _score in self.event_sources.items():
                if e != event["id"]:
                    continue
                raw = self.raw_items.get(r, {})
                stype, url = public_type(type_by_source.get(raw.get("source_id"), "unknown"), raw.get("metadata"),
                                         raw.get("source_url") or "")
                srcs.append({"type": stype, "name": SOURCE_NAMES.get(stype, stype), "url": url})
            event["_sources"] = srcs
        raw_by_event: dict[str, list[str]] = {}
        for (e, r) in self.event_sources:
            raw_by_event.setdefault(e, []).append(r)
        runs = [run for run in self.ai_runs
                if run.get("prompt_version") == PROMPT_VERSION and run.get("status") == "ok"
                and run.get("role", "primary") == "primary" and run.get("parsed_json")]
        attach_extras(events, raw_by_event, runs)
        return events

    def publishable_events(self) -> list[dict[str, Any]]:
        rows = [dict(r) for r in self.events.values() if r.get("status") == "published" and not r.get("needs_review")]
        rows.sort(key=lambda r: r.get("event_start") or "9999")
        return self._with_sources(rows)

    def recent_published_events(self, days: int) -> list[dict[str, Any]]:
        now = datetime.now(KST)
        since = now - timedelta(days=days)
        rows = [dict(r) for r in self.events.values()
                if r.get("status") == "published" and not r.get("needs_review") and r.get("event_start")
                and since <= datetime.fromisoformat(r["event_start"]) <= now]
        rows.sort(key=lambda r: r["event_start"], reverse=True)
        return self._with_sources(rows)

    def review_events(self) -> list[dict[str, Any]]:
        rows = [dict(r) for r in self.events.values() if r.get("needs_review")]
        return self._with_sources(rows)

    def start_ingest_run(self, source_type: str) -> str:
        run_id = str(uuid.uuid4())
        self.ingest_runs[run_id] = {"id": run_id, "source_type": source_type, "status": "running", "started_at": _now()}
        return run_id

    def finish_ingest_run(self, run_id: str, **fields: Any) -> None:
        self.ingest_runs[run_id].update({"finished_at": _now(), **fields})
