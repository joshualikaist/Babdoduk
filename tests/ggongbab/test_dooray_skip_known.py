# -*- coding: utf-8 -*-
"""A listed Dooray post that is already stored and finished is not downloaded again."""
from __future__ import annotations

from copy import deepcopy
from unittest.mock import Mock

import pytest

from ggongbab.collectors.dooray import DoorayCollector
from ggongbab.config import PROMPT_VERSION
from ggongbab.db.repository import CACHE_BATCH_SIZE, MemoryRepository, SupabaseRepository
from ggongbab.db.supabase_client import SupabaseClient, SupabaseError
from ggongbab.pipeline import Pipeline

from .conftest import FakeExtractor
from .test_pipeline_export import DOORAY_POST, future_extraction


def post(n: int, updated: str = "2026-09-18T05:03:00+00:00") -> dict:
    p = deepcopy(DOORAY_POST)
    p["id"] = str(3000000000 + n)
    p["updatedAt"] = updated
    p["files"] = []
    p["body"]["content"] = p["body"]["content"].replace("기업 설명회", f"기업 설명회 {n}").replace(
        '<img src="/files/abcdef123456">', "")
    return p


def summary(p: dict, with_updated: bool = True) -> dict:
    """A list entry: no body, as the list endpoint returns it."""
    s = {"id": p["id"], "subject": p["subject"], "createdAt": p["createdAt"]}
    if with_updated:
        s["updatedAt"] = p["updatedAt"]
    return s


class Client:
    def __init__(self, posts: list[dict], with_updated: bool = True):
        self.posts = {p["id"]: p for p in posts}
        self.with_updated = with_updated
        self.detail_calls: list[str] = []
        self.list_calls = 0

    def list_posts(self, project_id, page=0, size=100):
        self.list_calls += 1
        return [summary(p, self.with_updated) for p in self.posts.values()] if page == 0 else []

    def get_post(self, project_id, post_id):
        self.detail_calls.append(post_id)
        return self.posts[post_id]

    def list_post_files(self, project_id, post_id):
        return []


@pytest.fixture
def world(settings):
    settings.dooray_token = "x"
    return settings, MemoryRepository()


def run(settings, repo, client, **kw):
    collector = DoorayCollector(settings, client=client, known=repo.settled_posts, **kw)
    extractor = FakeExtractor(future_extraction)
    stats = Pipeline(settings, repo, extractor, [collector]).run()
    return collector, stats, extractor


def test_stored_posts_are_not_downloaded_again(world):
    settings, repo = world
    first = Client([post(1), post(2)])
    _, stats, _ = run(settings, repo, first)
    assert sorted(first.detail_calls) == ["3000000001", "3000000002"] and stats.ai_calls == 2

    second = Client([post(1), post(2)])
    collector, stats, extractor = run(settings, repo, second)
    assert second.detail_calls == [] and collector.skipped_known == 2
    assert extractor.calls == [] and stats.items_new == 0
    assert stats.items_seen == stats.ai_skipped == 2     # still counted as seen and cached


def test_only_the_new_post_is_downloaded(world):
    settings, repo = world
    run(settings, repo, Client([post(1), post(2)]))
    client = Client([post(1), post(2), post(3)])
    collector, stats, _ = run(settings, repo, client)
    assert client.detail_calls == ["3000000003"]
    assert collector.skipped_known == 2 and stats.items_new == 1 and stats.items_seen == 3


def test_an_edited_post_is_downloaded_again(world):
    settings, repo = world
    run(settings, repo, Client([post(1), post(2)]))
    client = Client([post(1), post(2, updated="2026-09-19T01:00:00+00:00")])
    collector, _, _ = run(settings, repo, client)
    assert client.detail_calls == ["3000000002"] and collector.skipped_known == 1


def test_list_without_updated_stamp_still_skips_stored_posts(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    client = Client([post(1)], with_updated=False)
    collector, _, _ = run(settings, repo, client)
    assert client.detail_calls == [] and collector.skipped_known == 1


def test_time_zone_spelling_does_not_count_as_an_edit(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    client = Client([post(1, updated="2026-09-18T14:03:00+09:00")])    # the same instant
    run(settings, repo, client)
    assert client.detail_calls == []


def test_a_post_whose_parse_failed_is_retried(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    repo.ai_runs.clear()                       # the stored item has no finished parse
    client = Client([post(1)])
    collector, _, _ = run(settings, repo, client)
    assert client.detail_calls == ["3000000001"] and collector.skipped_known == 0


def test_a_new_prompt_version_downloads_and_reparses(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    for row in repo.ai_runs:
        row["prompt_version"] = "an-older-prompt"
    client = Client([post(1)])
    _, stats, _ = run(settings, repo, client)
    assert client.detail_calls == ["3000000001"] and stats.ai_calls == 1


def test_an_event_without_a_link_is_not_settled(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    repo.event_sources.clear()
    client = Client([post(1)])
    run(settings, repo, client)
    assert client.detail_calls == ["3000000001"]


def test_refetch_all_downloads_every_post(world):
    settings, repo = world
    run(settings, repo, Client([post(1), post(2)]))
    settings.dooray_refetch_all = True
    client = Client([post(1), post(2)])
    collector, _, _ = run(settings, repo, client)
    assert sorted(client.detail_calls) == ["3000000001", "3000000002"] and collector.skipped_known == 0


def test_a_failing_lookup_downloads_every_post(world, capsys):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    client = Client([post(1)])
    collector = DoorayCollector(settings, client=client, known=Mock(side_effect=SupabaseError("down")))
    items = collector.collect()
    assert client.detail_calls == ["3000000001"] and len(items) == 1
    assert "lookup failed (SupabaseError)" in capsys.readouterr().out


def test_without_a_lookup_nothing_is_skipped(world):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    client = Client([post(1)])
    DoorayCollector(settings, client=client).collect()
    assert client.detail_calls == ["3000000001"]


def test_the_log_line_carries_counts_only(world, capsys):
    settings, repo = world
    run(settings, repo, Client([post(1)]))
    capsys.readouterr()
    run(settings, repo, Client([post(1)]))
    out = capsys.readouterr().out
    assert "1 of 1 listed posts were already stored" in out and "3000000001" not in out


# --- the production repository, with synthetic PostgREST answers ------------------------------
@pytest.fixture
def prod():
    client = SupabaseClient("https://synthetic.invalid", "synthetic")
    repo = SupabaseRepository(client)
    repo._sources["dooray"] = "source"
    return repo, client


def stored(n: int, *, event: bool = True, linked: bool = True, stamp="2026-09-18T05:03:00+00:00") -> dict:
    return {"id": f"id-{n}", "external_id": str(n), "content_hash": f"hash-{n}", "stored_updated": stamp,
            "ai_parse_runs": [{"content_hash": f"hash-{n}", "is_event": event}],
            "event_sources": [{"event_id": "e"}] if linked else []}


def test_lookup_asks_for_ids_in_compact_batches_and_acknowledges_them(prod):
    repo, client = prod
    ids = [str(n) for n in range(1, CACHE_BATCH_SIZE + 6)]
    client._request = Mock(side_effect=lambda method, table, params, *rest, **kw:
                           [stored(int(i)) for i in params["external_id"][4:-1].split(",")] if method == "GET"
                           else [{"id": i, "content_hash": h} for i, h in zip(
                               params["id"][4:-1].split(","), params["content_hash"][4:-1].split(","))])
    result = repo.settled_posts("dooray", ids)
    assert set(result) == set(ids) and all(v == "2026-09-18T05:03:00+00:00" for v in result.values())
    gets = [c for c in client._request.call_args_list if c.args[0] == "GET"]
    patches = [c for c in client._request.call_args_list if c.args[0] == "PATCH"]
    assert len(gets) == len(patches) == 2                      # 25 + 6
    params = gets[0].args[2]
    assert params["source_id"] == "eq.source" and params["external_id"].startswith("in.(")
    assert params["ai_parse_runs.prompt_version"] == "eq." + PROMPT_VERSION
    assert "raw_text" not in params["select"] and "raw_html" not in params["select"]
    assert set(patches[0].args[3]) == {"last_seen_at"}


@pytest.mark.parametrize("case", ["not-event-unlinked", "stale-hash", "no-run", "no-event-flag"])
def test_unsettled_rows_are_left_out(prod, case):
    repo, client = prod
    rows = [stored(1), stored(2)]
    if case == "not-event-unlinked":
        rows[1] = stored(2, event=True, linked=False)
    elif case == "stale-hash":
        rows[1]["ai_parse_runs"][0]["content_hash"] = "old"
    elif case == "no-run":
        rows[1]["ai_parse_runs"] = []
    elif case == "no-event-flag":
        rows[1]["ai_parse_runs"][0]["is_event"] = None
    client._request = Mock(side_effect=[rows, [{"id": "id-1", "content_hash": "hash-1"}]])
    assert set(repo.settled_posts("dooray", ["1", "2"])) == {"1"}


def test_a_non_event_needs_no_link(prod):
    repo, client = prod
    client._request = Mock(side_effect=[[stored(1, event=False, linked=False)],
                                        [{"id": "id-1", "content_hash": "hash-1"}]])
    assert set(repo.settled_posts("dooray", ["1"])) == {"1"}


def test_unusual_ids_are_never_looked_up(prod):
    repo, client = prod
    client._request = Mock(return_value=[])
    assert repo.settled_posts("dooray", ["1),external_id.not.is.null,(2", "", "a b"]) == {}
    client._request.assert_not_called()


@pytest.mark.parametrize("failing", ["read", "write", "moved"])
def test_any_doubt_leaves_posts_to_the_normal_path(prod, failing):
    repo, client = prod
    if failing == "read":
        client._request = Mock(side_effect=SupabaseError("schema unavailable"))
    elif failing == "write":
        client._request = Mock(side_effect=[[stored(1)], SupabaseError("write failed")])
    else:
        client._request = Mock(side_effect=[[stored(1)], []])      # the row moved between read and write
    assert repo.settled_posts("dooray", ["1"]) == {}
