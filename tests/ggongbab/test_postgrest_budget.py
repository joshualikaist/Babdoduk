"""Exercise the production repository with synthetic PostgREST responses only."""
from unittest.mock import Mock

import pytest

from ggongbab.config import PROMPT_VERSION
from ggongbab.db.repository import CACHE_BATCH_SIZE, SupabaseRepository
from ggongbab.db.supabase_client import SupabaseClient, SupabaseError
from ggongbab.models import RawItem
from ggongbab.pipeline import Pipeline


@pytest.fixture
def batch():
    client = SupabaseClient("https://synthetic.invalid", "synthetic")
    repo = SupabaseRepository(client)
    repo._sources["manual"] = "source"
    items = [RawItem(source_type="manual", external_id=str(n), raw_html="synthetic HTML")
             for n in range(CACHE_BATCH_SIZE)]
    rows = [{"id": str(n), "external_id": item.external_id, "content_hash": item.content_hash,
             "origin": None, "ai_parse_runs": [{"content_hash": item.content_hash, "is_event": n != 0}],
             "event_sources": [{"event_id": "linked"}] if n else []}
            for n, item in enumerate(items)]
    client._request = Mock(side_effect=[rows, list(reversed(rows))])
    return repo, items, rows


def test_cached_run_uses_two_compact_requests_per_batch(batch, settings):
    repo, items, _ = batch
    collector = Mock(source_type="manual")
    collector.collect.return_value = items
    repo.start_ingest_run = Mock(return_value="run")
    repo.finish_ingest_run = Mock()
    stats = Pipeline(settings, repo, None, [collector]).run()
    assert stats.items_seen == stats.ai_skipped == len(items)
    assert stats.ai_calls == stats.ai_errors == stats.items_new == 0
    read, write = repo.client._request.call_args_list
    assert read.args[:2] == ("GET", "raw_items")
    params = read.args[2]
    assert params["ai_parse_runs.prompt_version"] == "eq." + PROMPT_VERSION
    assert params["ai_parse_runs.status"] == "eq.ok"
    assert params["ai_parse_runs.role"] == "eq.primary"
    assert params["ai_parse_runs.order"] == "created_at.desc"
    assert params["ai_parse_runs.limit"] == params["event_sources.limit"] == 1
    assert "raw_html" not in params["select"] and "raw_text" not in params["select"]
    assert write.args[:2] == ("PATCH", "raw_items")
    assert write.args[2]["select"] == "id,content_hash"
    assert write.args[2]["source_id"] == "eq.source"
    assert write.args[2]["content_hash"] == params["content_hash"]
    assert set(write.args[3]) == {"last_seen_at"}


@pytest.mark.parametrize("case", ["missing", "duplicate", "origin", "unlinked", "stale", "malformed", "changed", "schema"])
def test_ambiguous_batches_take_the_existing_per_item_path(batch, case):
    repo, items, rows = batch
    if case == "missing":
        rows.pop()
    elif case == "duplicate":
        items[0] = items[1]
    elif case == "origin":
        rows[0]["origin"] = "tip"
    elif case == "unlinked":
        rows[1]["event_sources"] = []
    elif case == "stale":
        rows[0]["ai_parse_runs"][0]["content_hash"] = "old"
    elif case == "malformed":
        rows[0]["ai_parse_runs"][0]["is_event"] = None
    elif case == "changed":
        repo.client._request.side_effect = [rows, rows[:-1]]
    elif case == "schema":
        repo.client._request.side_effect = SupabaseError("schema unavailable")
    assert not repo.touch_cached_batch(items)
    if case != "changed":
        assert all(call.args[0] == "GET" for call in repo.client._request.call_args_list)


def test_individual_writes_never_return_raw_content(batch):
    repo, items, _ = batch
    repo.client._request.side_effect = [None, [{"id": "new"}]]
    repo.touch_raw_item("old")
    assert repo.upsert_raw_item(items[0]) == {"id": "new"}
    touch, upsert = repo.client._request.call_args_list
    assert touch.kwargs["prefer"] == "return=minimal"
    assert upsert.args[2]["select"] == "id"


@pytest.mark.parametrize("encoding", ["gzip", "identity", "truncated", "error"])
def test_postgrest_compression_preserves_json_and_errors(monkeypatch, encoding):
    import gzip
    import io
    import urllib.error

    client = SupabaseClient("https://synthetic.invalid", "synthetic")

    def serve(request, **kwargs):
        assert request.get_header("Accept-encoding") == "gzip"
        headers = {"Content-Encoding": "gzip"} if encoding != "identity" else {}
        if encoding == "error":
            raise urllib.error.HTTPError(request.full_url, 400, "invalid", headers,
                                         io.BytesIO(gzip.compress(b'{"code":"42703"}')))
        raw = b'[{"id":1}]'
        data = gzip.compress(raw) if headers else raw
        response = io.BytesIO(data[:-3] if encoding == "truncated" else data)
        response.headers = headers
        return response

    monkeypatch.setattr("urllib.request.urlopen", serve)
    if encoding in ("error", "truncated"):
        with pytest.raises(SupabaseError, match="42703" if encoding == "error" else "invalid gzip"):
            client.select("events")
    else:
        assert client.select("events") == [{"id": 1}]
