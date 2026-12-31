# -*- coding: utf-8 -*-
"""Session refresh (owner request 2026-11-30, docs/SESSION_REFRESH.md).
Synthetic tabs behind a fake CDP client only: no browser, no Portal, no Dooray."""
from __future__ import annotations

from pathlib import Path

import pytest

from ggongbab import session_refresh as sr
from ggongbab.ops_policy import REASONS
from ggongbab.ops_storage import OpsError, atomic_json, read_json

ROOT = Path(__file__).resolve().parents[2]
NOW = 2_000_000_000.0
MAIL_HOST = "kaist.gov-dooray.com"
PORTAL = {"id": "p", "url": "https://portal.kaist.ac.kr/"}
PORTAL_LOGIN = {"id": "p", "url": "https://portal.kaist.ac.kr/common/login/login.do"}
SSO_MFA = {"id": "p", "url": "https://sso.kaist.ac.kr/auth/twofactor/mfa/login2Factor"}
MAIL = {"id": "m", "url": "https://kaist.gov-dooray.com/mail/systems/inbox"}
IDP = {"id": "m", "url": "https://kaist.gov-dooray.com/idp/multi"}
OTHER = {"id": "x", "url": "https://kaist.gov-dooray.com/project/tasks"}
CHROME = {"id": "c", "url": "chrome://omnibox-popup.top-chrome/"}


class Browser:
    """Answers only what the refresh may use: attach, one evaluation, one reload. Anything else fails the test."""

    def __init__(self, button=True):
        self.button, self.attached, self.expressions, self.reloads, self.closed = button, [], [], [], False

    def __call__(self, port):
        assert port == 9224
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def call(self, method, params=None, *, session=None, timeout=5):
        if method == "Target.attachToTarget":
            assert params["flatten"] is True
            self.attached.append(params["targetId"])
            return {"sessionId": "s-" + params["targetId"]}
        if method == "Runtime.evaluate":
            self.expressions.append((session, params["expression"]))
            return {"result": {"value": self.button}}
        if method == "Page.reload":
            assert params == {}
            self.reloads.append(session)
            return {}
        raise AssertionError(f"{method} is not allowed")


class Clock:
    def __init__(self):
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)


def run(local, *views, browser=None, now=NOW):
    """`views`: the tab lists seen in turn (before the press, after it, after the reload)."""
    browser = browser or Browser()
    calls = []
    clock = Clock()

    def targets(port):
        assert port == 9224
        calls.append(port)
        view = views[min(len(calls) - 1, len(views) - 1)]
        if isinstance(view, Exception):
            raise view
        return list(view)

    codes = sr.refresh(local, 9224, mail_host=MAIL_HOST, targets=targets, cdp=browser, now=lambda: now, sleep=clock.sleep)
    return codes, browser, clock


@pytest.fixture
def local(tmp_path):
    local = tmp_path / ".local"
    local.mkdir()
    atomic_json(local / "ops-control.json", {"enabled": True, "resume": NOW - 2 * 3600})
    return local


def test_a_logged_in_portal_and_the_mail_tab_are_both_reloaded(local):
    both = [CHROME, PORTAL, MAIL]
    codes, browser, clock = run(local, both)
    assert codes == ["SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_MAIL_RELOADED"]
    assert browser.attached == ["p", "m"] and browser.closed
    assert browser.expressions == [] and browser.reloads == ["s-p", "s-m"]
    assert clock.slept == [sr.PORTAL_SETTLE_SECONDS, sr.MAIL_SETTLE_SECONDS]


def test_no_script_is_ever_run_in_a_page(local):
    # Since 2026-12-01 both tabs are only reloaded (the browser's own refresh, F5); nothing is clicked or evaluated.
    assert not hasattr(sr, "PRESS_JS")
    _, browser, _ = run(local, [PORTAL, MAIL])
    assert browser.expressions == []


def test_a_login_or_verification_page_is_never_touched(local):
    for portal in (PORTAL_LOGIN, SSO_MFA):
        codes, browser, _ = run(local, [portal, IDP])
        assert codes == ["SESSION_REFRESH_PORTAL_LOGGED_OUT", "SESSION_REFRESH_MAIL_LOGGED_OUT"]
        assert browser.attached == [] and browser.expressions == [] and browser.reloads == []
    # Nothing reached a tab, so nothing counts toward the two hours.
    assert read_json(local / sr.STATE, {})["runs"] == []


def test_missing_tabs_are_only_reported(local):
    codes, browser, _ = run(local, [CHROME, OTHER])
    assert codes == ["SESSION_REFRESH_PORTAL_NO_TAB", "SESSION_REFRESH_MAIL_NO_TAB"]
    assert browser.attached == []


def test_a_session_that_ended_during_the_refresh_is_reported_as_ended(local):
    codes, _, _ = run(local, [PORTAL, MAIL], [PORTAL_LOGIN, IDP])
    assert codes == ["SESSION_REFRESH_PORTAL_SESSION_ENDED", "SESSION_REFRESH_MAIL_SESSION_ENDED"]


def test_it_runs_at_most_once_in_100_minutes_and_fourteen_times_a_day(local):
    assert run(local, [PORTAL, MAIL])[0][0] == "SESSION_REFRESH_PORTAL_RELOADED"
    codes, browser, _ = run(local, [PORTAL, MAIL], now=NOW + 99 * 60)
    assert codes == ["SESSION_REFRESH_TOO_SOON"] and browser.attached == []
    assert run(local, [PORTAL, MAIL], now=NOW + 2 * 3600)[0][0] == "SESSION_REFRESH_PORTAL_RELOADED"
    state = read_json(local / sr.STATE, {})
    state["runs"] = [NOW - 1000 * i - 6000 for i in range(sr.DAILY_MAX)]
    atomic_json(local / sr.STATE, state)
    assert run(local, [PORTAL, MAIL], now=NOW + 3 * 3600)[0] == ["SESSION_REFRESH_TOO_SOON"]


def test_the_session_age_of_every_run_is_kept_so_the_effect_can_be_measured(local):
    run(local, [PORTAL, MAIL])
    last = read_json(local / sr.STATE, {})["last"]
    assert last["minutes_since_login"] == 120 and last["at"] == NOW
    assert last["codes"] == ["SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_MAIL_RELOADED"]
    # No state holds a cookie, token, address or page text: only timestamps, minutes and fixed codes.
    assert set(read_json(local / sr.STATE, {})) == {"runs", "last"} and set(last) == {"at", "codes", "minutes_since_login"}


def test_nothing_runs_while_the_operations_are_switched_off(local):
    atomic_json(local / "ops-control.json", {"enabled": False, "resume": NOW})
    codes, browser, _ = run(local, [PORTAL, MAIL])
    assert codes == ["SESSION_REFRESH_OPS_DISABLED"] and browser.attached == []


def test_an_unreachable_browser_is_reported_not_raised(local):
    assert run(local, OpsError("OPS_BROWSER_TARGETS_UNAVAILABLE"))[0] == ["SESSION_REFRESH_BROWSER_UNAVAILABLE"]

    class Broken(Browser):
        def call(self, *args, **kwargs):
            raise OpsError("OPS_BROWSER_CDP_ERROR")

    codes, _, _ = run(local, [PORTAL, MAIL], browser=Broken())
    assert codes[-1] == "SESSION_REFRESH_BROWSER_UNAVAILABLE"


def test_every_code_it_logs_is_a_declared_fixed_code():
    assert sr.CODES <= REASONS


def test_a_run_during_an_easy_login_attempt_waits_its_turn(local, monkeypatch):
    # It takes the Easy Login lock, so a login in progress is never disturbed.
    import ggongbab.portal_list_state as state

    def busy(path):
        assert Path(path).name == "easy-login.lock"
        raise state.ListStateError("busy")

    monkeypatch.setattr(state, "poller_lock", busy)
    monkeypatch.setattr("ggongbab.ops_browser.slot_for", lambda root, role: type("S", (), {"port": 9224})())
    assert sr.run(local.parent) == 0
    assert "SESSION_REFRESH_BUSY" in (local / sr.LOG).read_text(encoding="utf-8")


def test_the_worker_action_and_the_two_hour_timer_are_installed_by_name():
    workers = (ROOT / "scripts/windows/ggongbab_workers.py").read_text(encoding="utf-8")
    assert '"session-refresh"' in workers and "ggongbab.session_refresh" in workers
    timer = (ROOT / "scripts/linux/babdoduk-session-refresh.timer").read_text(encoding="utf-8")
    assert "OnCalendar=*-*-* 00/2:07:00" in timer  # every second hour around the clock, the owner sleeps 03:00-10:00
    service = (ROOT / "scripts/linux/babdoduk-session-refresh.service").read_text(encoding="utf-8")
    assert "Type=oneshot" in service and "ggongbab_workers.py session-refresh" in service and "NoNewPrivileges=yes" in service


def test_recheck_skips_only_the_mail_refresh_and_does_not_spend_a_mail_only_run(local):
    with sr.dooray_tab_lock(local) as held:
        assert held
        codes, browser, clock = run(local, [MAIL])
        assert codes == ["SESSION_REFRESH_PORTAL_NO_TAB", "SESSION_REFRESH_MAIL_BUSY"]
        assert not browser.attached and not clock.slept
        assert read_json(local / sr.STATE, {})["runs"] == []
        codes, browser, clock = run(local, [PORTAL, MAIL])
        assert codes == ["SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_MAIL_BUSY"]
        assert browser.reloads == ["s-p"] and clock.slept == [sr.PORTAL_SETTLE_SECONDS]
    assert run(local, [MAIL], now=NOW + 7200)[1].reloads == ["s-m"]


@pytest.mark.parametrize("timeout", [False, True])
def test_mail_refresh_holds_lock_through_settle_even_if_the_reply_times_out(local, timeout):
    observed = []

    def check_lock(seconds):
        with sr.dooray_tab_lock(local) as held:
            observed.append((seconds, held))

    class Checked(Browser):
        def call(self, method, *args, **kwargs):
            if method == "Page.reload":
                check_lock(0)
                if timeout:
                    raise OpsError()
            return super().call(method, *args, **kwargs)

    codes = sr.refresh(local, 9224, mail_host=MAIL_HOST, targets=lambda _: [MAIL], cdp=Checked(),
                       now=lambda: NOW, sleep=check_lock)
    assert codes[-1] == ("SESSION_REFRESH_BROWSER_UNAVAILABLE" if timeout else "SESSION_REFRESH_MAIL_RELOADED")
    assert observed == [(0, False), (sr.MAIL_SETTLE_SECONDS, False)]
    with sr.dooray_tab_lock(local) as held:
        assert held


def test_do_not_reload_mail_tab_that_changed_to_login_while_portal_reloaded(local):
    codes, browser, _ = run(local, [PORTAL, MAIL], [PORTAL, IDP])
    assert codes == ["SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_MAIL_SESSION_ENDED"]
    assert browser.attached == ["p"]
