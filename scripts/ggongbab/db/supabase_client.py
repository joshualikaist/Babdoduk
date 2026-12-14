# -*- coding: utf-8 -*-
"""Minimal PostgREST client for Supabase using only the standard library.

The Supabase secret key (SUPABASE_SECRET_KEY, formerly the service-role key) is
used exclusively here, in backend jobs. It is never written to logs, JSON exports
or the frontend.
"""
from __future__ import annotations

import gzip
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
import zlib
from typing import Any, Optional

from ..run_budget import budget

UA = "BabdodukGgongbab/1.0 (+https://github.com/joshualikaist/Babdoduk)"


class SupabaseError(Exception):
    pass


class SupabaseClient:
    def __init__(self, url: str, secret_key: str, timeout: int = 30):
        if not url or not secret_key:
            raise SupabaseError("SUPABASE_URL and SUPABASE_SECRET_KEY are required")
        self.rest = url.rstrip("/") + "/rest/v1"
        self.key = secret_key
        self.timeout = timeout
        self._ctx = ssl.create_default_context()

    def _request(self, method: str, table: str, params: Optional[dict[str, Any]] = None,
                 body: Any = None, prefer: str = "") -> Any:
        url = f"{self.rest}/{table}"
        if params:
            url += "?" + urllib.parse.urlencode(params, safe="*.,()=:")
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "Content-Type": "application/json",
            "User-Agent": UA,
        }
        if prefer:
            headers["Prefer"] = prefer
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=headers)

        def read_body(response):
            data = response.read()
            if budget:
                budget.received(len(data))
            if response.headers.get("Content-Encoding", "").lower() == "gzip":
                try:
                    return gzip.decompress(data)
                except (OSError, EOFError, zlib.error) as exc:
                    raise SupabaseError(f"{method} {table}: invalid gzip response") from exc
            return data

        if budget:
            budget.before_db()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self._ctx) as res:
                raw = read_body(res)
        except urllib.error.HTTPError as exc:
            detail = read_body(exc).decode("utf-8", "replace")[:300]
            raise SupabaseError(f"{method} {table}: HTTP {exc.code} {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise SupabaseError(f"{method} {table}: {exc.__class__.__name__}") from exc
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return None

    # ------------------------------------------------------------------
    def select_all(self, table: str, params: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
        """Strict full publication read. Caller supplies a deterministic unique order.

        Read until empty even when a server caps pages below the requested limit.
        An invalid response or safety bound is a failure, never an empty feed.
        """
        rows = []
        for _ in range(10000):
            page = self._request("GET", table, {"select": "*", **(params or {}),
                                               "limit": 100, "offset": len(rows)})
            if not isinstance(page, list) or not all(isinstance(r, dict) for r in page):
                raise SupabaseError("PUBLICATION_READ_INVALID")
            if not page:
                return rows
            rows.extend(page)
        raise SupabaseError("PUBLICATION_READ_INCOMPLETE")

    def rpc(self, fn: str, body: dict[str, Any], *, returning: bool = False) -> Any:
        return self._request("POST", f"rpc/{fn}", body=body,
                             prefer="return=representation" if returning else "return=minimal")

    def select(self, table: str, params: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
        params = {"select": "*", **(params or {})}
        result = self._request("GET", table, params)
        return result if isinstance(result, list) else []

    def insert(self, table: str, rows: list[dict[str, Any]] | dict[str, Any], returning: bool = True) -> list[dict[str, Any]]:
        body = rows if isinstance(rows, list) else [rows]
        result = self._request("POST", table, body=body, prefer="return=representation" if returning else "return=minimal")
        return result if isinstance(result, list) else []

    def upsert(self, table: str, rows: list[dict[str, Any]] | dict[str, Any], on_conflict: str,
               ignore_duplicates: bool = False, *, select: str = "*") -> list[dict[str, Any]]:
        body = rows if isinstance(rows, list) else [rows]
        resolution = "ignore-duplicates" if ignore_duplicates else "merge-duplicates"
        result = self._request("POST", table, {"on_conflict": on_conflict, "select": select}, body,
                               prefer=f"resolution={resolution},return=representation")
        return result if isinstance(result, list) else []

    def update(self, table: str, match: dict[str, Any], values: dict[str, Any], *,
               returning: bool = True) -> list[dict[str, Any]]:
        params = {k: f"eq.{v}" for k, v in match.items()}
        result = self._request("PATCH", table, params, values,
                               prefer="return=representation" if returning else "return=minimal")
        return result if isinstance(result, list) else []

    def touch_cached_rows(self, source_id: str, ids: list[str], hashes: list[str], seen_at: str) -> bool:
        """Only acknowledge rows whose stored content still matches the cache probe."""
        if not ids or not hashes:
            return False
        result = self._request("PATCH", "raw_items", {
            "source_id": f"eq.{source_id}", "id": f"in.({','.join(ids)})",
            "content_hash": f"in.({','.join(hashes)})", "select": "id,content_hash",
        }, {"last_seen_at": seen_at}, prefer="return=representation")
        return (isinstance(result, list) and len(result) == len(ids)
                and {(row["id"], row["content_hash"]) for row in result} == set(zip(ids, hashes)))

    def ping(self) -> bool:
        self._request("GET", "sources", {"select": "id", "limit": 1})
        return True
