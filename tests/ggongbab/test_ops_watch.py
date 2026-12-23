import datetime as dt
import importlib.util
import sys
import types
from pathlib import Path

import pytest

from ggongbab.run_budget import Budget
import ops_watch as watch
from ops_guard import check_sql


@pytest.fixture(autouse=True)
def shared_modules_of_this_checkout(monkeypatch):
    """ops_watch imports the break slots from ~/Babdoduk-ops. The tests read this checkout instead and
    leave sys.path as they found it. ggongbab/dispatch.py is a lab-only file: where it is absent (main),
    its two constants are supplied here with the owner's hours."""
    monkeypatch.setattr(watch, "ROOT", Path(__file__).resolve().parents[2])
    monkeypatch.setattr(sys, "path", list(sys.path))
    if importlib.util.find_spec("ggongbab.dispatch") is None:
        monkeypatch.setitem(sys.modules, "ggongbab.dispatch",
                            types.SimpleNamespace(BREAK_MONTHS=(1, 2), BREAK_SLOT_HOURS=(9, 12, 18)))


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


@pytest.mark.parametrize("marks, state", [
    ([], ""), (["BBMODEL1 backup"], "backup"), (["BBMODEL1 none"], "none"),
    (["BBMODEL1 backup", "BBMODEL1 none"], "none"), (["BBMODEL1 other"], "")])
def test_a_missing_ai_model_is_told_at_once_and_only_once(monkeypatch, marks, state):
    now = dt.datetime(2026, 12, 14, 19, tzinfo=watch.KST)
    notes = [{"message": m} for m in marks + ["BBOPS1 refresh 80 210000 1 0"]]
    run = {"status": "completed", "id": 7, "run_attempt": 1, "conclusion": "success",
           "created_at": "2026-12-14T09:00:00Z", "updated_at": "2026-12-14T09:10:00Z"}
    monkeypatch.setattr(watch, "github", lambda path: notes if "annotations" in path else
                        {"jobs": [{"name": "refresh", "id": 5}]} if "jobs" in path else {"workflow_runs": [run]})
    kept = {"start": "2026-12-14T08:00:00Z", "rows": {}}       # a state file from before this check
    issues = watch.collect(kept, now)
    assert issues == ({watch.MODEL_ISSUES[state]} if state else set())
    assert kept["rows"] == {"7-1": [80, 210000, 1, 0]}
    if state:
        text, kept["sent"], _ = watch.message(kept, now, issues, "")
        assert watch.MODEL_ISSUES[state] in text                # the first check already sends
        assert watch.message(kept, now, watch.collect(kept, now), "") is None
    # A day later the run has left the window and so has its warning.
    run["created_at"] = run["updated_at"] = "2026-12-16T09:00:00Z"
    run["id"] = 8
    notes[:] = [{"message": "BBOPS1 refresh 80 210000 0 0"}]
    assert not watch.collect(kept, now + dt.timedelta(days=2)) and not kept["models"]


def test_break_schedule_does_not_raise_the_three_hour_alarm():
    """January and February refresh at 09, 12 and 18 o'clock (owner 2026-12-21): the hours between
    two slots are not a failure, a slot that never succeeded is."""
    def at(month, day, hour, minute=0):
        return dt.datetime(2027, month, day, hour, minute, tzinfo=watch.KST)

    def late(now, *successes):
        return watch.refresh_overdue(now, [t.timestamp() for t in successes])
    on_time = [at(1, 6, 9, 12), at(1, 6, 12, 12), at(1, 6, 18, 12)]
    for hour in range(24):
        for minute in (0, 30, 59):
            now = at(1, 6, hour, minute)
            assert not late(now, at(1, 5, 18, 12), *[t for t in on_time if t <= now]), (hour, minute)
    yesterday = at(1, 5, 18, 12)
    assert not late(at(1, 6, 10, 29), yesterday) and late(at(1, 6, 10, 30), yesterday)
    assert not late(at(1, 6, 13, 29), on_time[0]) and late(at(1, 6, 13, 30), on_time[0])
    assert late(at(2, 28, 19, 30), at(2, 28, 12, 12)) and not late(at(2, 28, 22, 0), at(2, 28, 12, 12))
    assert late(at(1, 6, 10, 30)) == "방학 정해진 시각 갱신 성공 기록 없음"


def test_term_time_alarm_is_unchanged():
    def late(month, day, hour, ago):
        now = dt.datetime(2027, month, day, hour, tzinfo=watch.KST)
        return watch.refresh_overdue(now, [now.timestamp() - ago])
    assert late(3, 2, 11, 10800) == late(3, 2, 21, 10800) == "최근 3시간 갱신 성공 기록 없음"
    assert not late(3, 2, 11, 10799) and not late(3, 2, 10, 99999) and not late(3, 2, 22, 99999)


@pytest.mark.parametrize("when, warned", [
    ((2027, 1, 6, 9), False), ((2027, 1, 6, 11), False), ((2027, 1, 6, 12), True),
    ((2027, 3, 2, 2), False), ((2027, 3, 2, 3), True)])
def test_a_missing_menu_is_judged_after_the_first_run_of_the_day(monkeypatch, when, warned):
    import json
    now = dt.datetime(*when, tzinfo=watch.KST)
    pages = {"index.html?nocount=1": b"<html>", "data/ggongbab/latest.json": b'{"events": []}',
             "data/kaist-menu/latest.json": json.dumps({"date": "2026-12-31"}).encode()}
    monkeypatch.setattr(watch, "site", pages.__getitem__)
    monkeypatch.setattr(watch, "collect", lambda state, now: set())
    monkeypatch.setattr(watch, "security", set)
    _, issues = watch.inspect({}, now)
    assert ("오늘 학식 미갱신" in issues) is warned
