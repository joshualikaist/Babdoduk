import datetime as dt
from pathlib import Path

import pytest

from ggongbab.run_budget import Budget
import ops_watch as watch
from ops_guard import check_sql


def test_refresh_and_sync_are_bounded():
    root = Path(__file__).resolve().parents[2]
    workflow = (root / ".github/workflows/ggongbab-refresh.yml").read_text()
    for stage in ("refresh", "sync"):
        assert f"BABDODUK_BUDGET_STAGE: {stage}" in workflow
    sql = "\n".join(p.read_text() for p in sorted((root / "supabase/migrations").glob("*.sql")))
    assert {"raw_items", "ggongbab_tip_secret", "calendar_feeds"} <= check_sql(sql)
    for extra in ("create table public.example (id int);", "alter table public.events disable row level security;",
                  "grant select on public.raw_items to anon;"):
        with pytest.raises(ValueError):
            check_sql(sql + "\n" + extra)


@pytest.mark.parametrize("bound", ["db", "ai", "wire"])
def test_stop_before_excess_requests(bound, capsys):
    b = Budget("refresh")
    for _ in range(500):
        b.before_db()
    for _ in range(10):
        b.before_ai()
    b.received(1_500_000)
    with pytest.raises(SystemExit):
        {"db": b.before_db, "ai": b.before_ai, "wire": lambda: b.received(1)}[bound]()
    b.report()
    msg = capsys.readouterr().out.split("::")[-1]
    totals = watch.totals([{"message": msg}, {"message": msg}, {"message": "ignore"}])
    assert totals == [500, 1500000 + (bound == "wire"), 10, 1]
    assert "갱신 안전 한도 도달" in watch.forecast({"run": totals})[1]


def test_monitor_uses_both_stages_and_distinguishes_missing_data():
    assert watch.totals([]) is None
    row = watch.totals([{"message": f"BBOPS1 {stage} 22 1300000 0 0"} for stage in ("refresh", "sync")])
    assert row == [44, 2_600_000, 0, 0]
    summary, issues = watch.forecast(dict.fromkeys(range(4), row))
    assert "3.74GB" in summary and len(issues) == 2


def test_alerts_debounce_deduplicate_rearm_and_sunday():
    state = {}
    now = dt.datetime(2026, 12, 14, 19, tzinfo=watch.KST)
    assert watch.message(state, now, {"failure"}, "") is None
    _, state["sent"], _ = watch.message(state, now, {"failure"}, "")
    assert watch.message(state, now, {"failure"}, "") is None
    assert watch.message(state, now, set(), "") is None
    assert not state["sent"]
    assert watch.message(state, now, {"비밀키 경고"}, "")
    sun = now - dt.timedelta(days=1)
    _, _, state["weekly"] = watch.message(state, sun, set(), "")
    assert watch.message(state, sun, set(), "") is None


def test_db_integration_counts_wire_before_decompression(monkeypatch):
    import gzip
    import io
    from ggongbab.db import supabase_client as db

    b = Budget("refresh")
    monkeypatch.setattr(db, "budget", b)
    data = gzip.compress(b"[]")
    result = io.BytesIO(data)
    result.headers = {"Content-Encoding": "gzip"}
    monkeypatch.setattr(db.urllib.request, "urlopen", lambda *a, **kw: result)
    client = db.SupabaseClient("https://synthetic.invalid", "test")
    assert client.select("events") == []
    assert (b.requests, b.wire) == (1, len(data))
    b.requests = 500
    with pytest.raises(SystemExit):
        client.select("events")


def test_poll_uses_only_numeric_annotations(monkeypatch):
    calls = []
    now = dt.datetime(2026, 12, 14, 19, tzinfo=watch.KST)
    state = {"start": "2026-12-14T08:00:00Z"}

    def github(path):
        calls.append(path)
        if "annotations" in path:
            return [{"message": "BBOPS1 refresh 80 210000 0 0"}]
        if "jobs" in path:
            return {"jobs": [{"name": "refresh", "id": 56}]}
        return {"workflow_runs": [{"status": "completed", "id": 123, "run_attempt": 1, "conclusion": "success",
                                    "created_at": "2026-12-14T09:00:00Z", "updated_at": "2026-12-14T09:10:00Z"}]}

    monkeypatch.setattr(watch, "github", github)
    assert not watch.collect(state, now)
    assert not watch.collect(state, now)
    assert state["rows"] == {"123-1": [80, 210000, 0, 0]}
    assert calls.count("check-runs/56/annotations?per_page=100") == 1
