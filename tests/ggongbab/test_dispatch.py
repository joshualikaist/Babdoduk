# -*- coding: utf-8 -*-
"""Option A trigger: debounced, main-only workflow_dispatch; fakes only, no network or credential store."""
from __future__ import annotations

import json
import urllib.error

import pytest

from ggongbab import dispatch

T0 = 1_790_570_000.0
TOKEN = "github_pat_" + "S" * 60


class FakeResponse:
    def __init__(self, status=204):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Opener:
    def __init__(self, status=204, error=None):
        self.status, self.error, self.requests = status, error, []

    def __call__(self, request, timeout=None):
        self.requests.append({"url": request.full_url, "method": request.get_method(),
                              "body": json.loads(request.data.decode("utf-8")),
                              "auth": request.get_header("Authorization")})
        if self.error:
            raise self.error
        if self.status >= 400:
            raise urllib.error.HTTPError(request.full_url, self.status, "x", {}, None)
        return FakeResponse(self.status)


def call(tmp_path, opener, *, new=True, now=T0, token=TOKEN, source="radar"):
    return dispatch.request_refresh(tmp_path / "dispatch-state.json", new_candidates=new, source=source, now=now,
                                    token_provider=lambda: token, opener=opener)


def test_one_new_candidate_dispatches_the_cloud_refresh_on_main(tmp_path):
    opener = Opener()
    assert call(tmp_path, opener) == dispatch.DISPATCHED
    [req] = opener.requests
    assert req["method"] == "POST"
    assert req["url"] == "https://api.github.com/repos/joshualikaist/Babdoduk/actions/workflows/ggongbab-refresh.yml/dispatches"
    assert req["body"] == {"ref": "main", "inputs": {"mode": "full", "source": "radar"}}
    assert req["auth"] == f"Bearer {TOKEN}"


def test_the_token_never_reaches_state_or_result(tmp_path):
    code = call(tmp_path, Opener())
    assert TOKEN not in code
    assert TOKEN not in (tmp_path / "dispatch-state.json").read_text(encoding="utf-8")


def test_without_a_stored_token_nothing_is_sent(tmp_path):
    opener = Opener()
    assert call(tmp_path, opener, token=None) == dispatch.NOT_CONFIGURED
    assert opener.requests == []


def test_nothing_new_sends_nothing(tmp_path):
    opener = Opener()
    assert call(tmp_path, opener, new=False) == dispatch.NOTHING_NEW
    assert opener.requests == []


def test_a_second_candidate_inside_the_window_waits_and_the_next_cycle_sends_it(tmp_path):
    opener = Opener()
    assert call(tmp_path, opener, now=T0) == dispatch.DISPATCHED
    assert call(tmp_path, opener, now=T0 + 120) == dispatch.DEBOUNCED
    assert call(tmp_path, opener, new=False, now=T0 + 200) == dispatch.DEBOUNCED
    assert call(tmp_path, opener, new=False, now=T0 + 301) == dispatch.DISPATCHED
    assert call(tmp_path, opener, new=False, now=T0 + 700) == dispatch.NOTHING_NEW
    assert len(opener.requests) == 2


def test_daily_cap(tmp_path):
    opener = Opener()
    for i in range(dispatch.DAILY_CAP):
        assert call(tmp_path, opener, now=T0 + i * 301) == dispatch.DISPATCHED
    assert call(tmp_path, opener, now=T0 + dispatch.DAILY_CAP * 301) == dispatch.DAILY_LIMIT
    assert len(opener.requests) == dispatch.DAILY_CAP


@pytest.mark.parametrize("status,code", [(401, dispatch.AUTH_FAILED), (403, dispatch.AUTH_FAILED),
                                         (404, dispatch.REJECTED), (422, dispatch.REJECTED)])
def test_refusals_are_reported_and_stay_pending(tmp_path, status, code):
    opener = Opener(status=status)
    assert call(tmp_path, opener) == code
    state = dispatch.DispatchState.load(tmp_path / "dispatch-state.json")
    assert state.pending and state.last_result == code and state.count == 0


def test_a_network_failure_is_retried_on_the_next_cycle(tmp_path):
    assert call(tmp_path, Opener(error=urllib.error.URLError("down"))) == dispatch.TRANSPORT_FAILED
    assert call(tmp_path, Opener(), new=False, now=T0 + 60) == dispatch.DISPATCHED


def test_the_ref_is_not_a_parameter_and_unknown_sources_are_refused(tmp_path):
    import inspect

    assert "ref" not in inspect.signature(dispatch.request_refresh).parameters
    with pytest.raises(ValueError):
        call(tmp_path, Opener(), source="anything")


def test_the_mailbox_agent_refuses_two_writers():
    import dooray_web_agent as agent
    from ggongbab.web.exit_codes import UiContractError

    args = agent.build_parser().parse_args(["--run", "--dispatch-refresh", "--run-pipeline"])
    with pytest.raises(UiContractError):
        agent.cmd_run(args)


# --- the token store on the Linux operations PC (2026-11-03) ------------------------------------
posix_only = pytest.mark.skipif(__import__("os").name == "nt", reason="the Windows store is Credential Manager")


@posix_only
def test_the_default_token_comes_from_the_operators_0600_file(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    opener = Opener()
    state = tmp_path / "dispatch-state.json"
    assert dispatch.request_refresh(state, new_candidates=True, now=T0, opener=opener) == dispatch.NOT_CONFIGURED
    assert opener.requests == []
    from ggongbab import ops_credentials
    assert ops_credentials.write_credential(TOKEN, dispatch.CREDENTIAL_TARGET)
    stored = ops_credentials.store_dir() / dispatch.CREDENTIAL_TARGET.replace("/", "_")
    assert stored.stat().st_mode & 0o777 == 0o600
    assert dispatch.request_refresh(state, new_candidates=False, now=T0 + 1, opener=opener) == dispatch.DISPATCHED
    assert opener.requests[0]["auth"] == f"Bearer {TOKEN}" and TOKEN not in state.read_text()
    os.chmod(stored, 0o644)
    assert dispatch.read_token() is None


@posix_only
def test_the_operator_command_stores_reports_and_removes_without_printing_the_token(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    path = Path(__file__).resolve().parents[2] / "scripts" / "dispatch_ggongbab_refresh.py"
    spec = importlib.util.spec_from_file_location("dispatch_cli_under_test", path)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(cli, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": TOKEN)
    assert cli.main(["--status"]) == 0 and "token stored     : no" in capsys.readouterr().out
    assert cli.main(["--store-token"]) == 0
    assert cli.main(["--status"]) == 0
    out = capsys.readouterr().out
    assert "token stored     : yes" in out and TOKEN not in out and str(tmp_path / "config") in out
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "not-a-token")
    assert cli.main(["--store-token"]) == 1 and dispatch.read_token() == TOKEN
    assert cli.main(["--remove-token"]) == 0 and dispatch.read_token() is None
    assert TOKEN not in capsys.readouterr().out


def test_keepalive_refreshes_after_half_an_hour_without_a_dispatch(tmp_path):
    """GitHub runs the 30-minute schedule only a few times a day (2026-11-03), so a quiet radar call
    asks for a run itself when none went out for KEEPALIVE_SECONDS."""
    opener, state = Opener(), tmp_path / "dispatch-state.json"

    def quiet(now, keepalive=True):
        return dispatch.request_refresh(state, new_candidates=False, now=now, keepalive=keepalive,
                                        token_provider=lambda: TOKEN, opener=opener)
    assert quiet(T0) == dispatch.DISPATCHED
    assert quiet(T0 + 60) == dispatch.NOTHING_NEW
    assert quiet(T0 + dispatch.KEEPALIVE_SECONDS - 1) == dispatch.NOTHING_NEW
    assert quiet(T0 + dispatch.KEEPALIVE_SECONDS, keepalive=False) == dispatch.NOTHING_NEW
    assert quiet(T0 + dispatch.KEEPALIVE_SECONDS) == dispatch.DISPATCHED
    assert len(opener.requests) == 2 and all(r["body"]["inputs"]["mode"] == "full" for r in opener.requests)


def test_idle_schedule_and_cloud_success(tmp_path):
    import json
    from datetime import datetime
    state = tmp_path / "dispatch-state.json"
    def due(day, hour, elapsed):
        now = datetime(2026, 12, day, hour, tzinfo=dispatch.KST).timestamp()
        return dispatch.quiet_refresh_due(state, now - elapsed, now)
    assert not due(15, 7, 86400)
    assert not due(15, 22, 86400)
    assert due(15, 8, 1800)
    for hour in range(8, 22):
        assert not due(15, hour, 1799)
        assert due(15, hour, 1800)
    assert not due(19, 10, 7199)
    assert due(20, 11, 7200)
    recent = datetime(2026, 12, 15, 10, 55, tzinfo=dispatch.KST).timestamp()
    (tmp_path / "ops-watch.json").write_text(json.dumps({"last_refresh": recent}))
    assert not due(15, 11, 4000)


def test_winter_break_keepalive_only_backs_up_a_missed_slot(tmp_path):
    """January and February: the cloud schedule runs at 09:07, 12:07 and 18:07 KST; the radar steps in
    for a slot only when no refresh started within 45 minutes of it."""
    import json
    from datetime import datetime
    state = tmp_path / "dispatch-state.json"

    def at(month, day, hour, minute=0):
        return datetime(2027, month, day, hour, minute, tzinfo=dispatch.KST).timestamp()

    def due(now, last):
        return dispatch.quiet_refresh_due(state, last, now)
    day = at(1, 6, 0)                                   # a Wednesday, no refresh yet that day
    for hour, minute in ((8, 59), (9, 0), (9, 44), (12, 44), (18, 44), (22, 30)):
        assert not due(at(1, 6, hour, minute), day - 3600), (hour, minute)   # before a slot, inside the grace, or after 22
    assert due(at(1, 6, 9, 45), day - 3600)             # the 09:07 run never started
    assert due(at(1, 6, 11, 30), day - 3600)            # and it is still owed later in the morning
    assert due(at(1, 6, 12, 45), at(1, 6, 9, 50))       # nothing since the morning slot
    assert due(at(1, 6, 18, 45), at(1, 6, 12, 10))
    assert not due(at(1, 6, 9, 45), at(1, 6, 9, 10))    # the scheduled run did start
    assert not due(at(1, 6, 15, 0), at(1, 6, 12, 20))   # between slots nothing is due
    assert due(at(2, 27, 9, 45), at(2, 26, 18, 10))     # February too, and a Saturday-or-weekday alike
    assert due(at(1, 9, 9, 45), at(1, 8, 18, 10))       # a Saturday is the same
    recent = at(1, 6, 9, 12)
    (tmp_path / "ops-watch.json").write_text(json.dumps({"last_refresh": recent}))
    assert not due(at(1, 6, 9, 50), day - 3600)         # the watch saw the cloud run
    # Outside the break the old 30-minute rule is unchanged, including 1 March.
    assert due(at(3, 1, 8, 30), at(3, 1, 8, 0))
    assert due(at(12, 31, 12, 30), at(12, 31, 12, 0))

